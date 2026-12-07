"""Mkdocs plugin that patches the mkdocstrings intersphinx inventory to be more compatible with Sphinx projects.

# Features

## Project Version
The `Version` field in the inventory file is used by Sphinx projects to generate link titles,
but in mkdocstrings projects the field is always set to `0.0.0`.

If the `package` config field is set and the named package is installed then this plugin will
set the version in the inventory file to the corresponding package version.

## `std` Domain Support
In terms of cross-project linking, Mkdocstrings fully supports programming language domains such as `py`.
However, for the Sphinx `std` domain it only supports *consuming* references from other projects,
it doesn't support exporting `std` objects in its own inventory.
This can pose a problem when migrating from Sphinx if other Sphinx projects are referencing your
project via `std:doc` or `std:label` references.

This plugin re-enables limited support for exporting `std:doc` and `std:label` objects.
Each role can be enabled by adding `label` or `doc` to the `roles` config field, e.g.:

```md
# Enable both roles
roles: ["label", "doc"]
```

### Labels

Labels are defined by adding a `_label` attribute to a heading.
The attribute name can be changed by setting the `label_attr` config field.

Adding attributes to markdown items requires [`attr_list`](https://python-markdown.github.io/extensions/attr_list/).

Adding `_label` with no value tells the plugin to export the heading using its existing ID
as the label name. You can also assign a value to `_label` to override the label name
without changing the heading ID:

```md
<!-- Exported as `my-heading` -->
# My Heading { _label }

<!-- Exported as `other-heading` -->
# My Other Heading { #other-heading _label }

<!-- Exported as `yet-another-heading` -->
# Another Heading { _label="yet-another-heading" }
```

You can also define labels using [markdown anchors](https://mkdocstrings.github.io/autorefs/#markdown-anchors)
from the `autorefs` plugin:

```md
<!-- Exported as `alternate-name` -->
[](){ #alternate-name _label }
# My Heading

<!-- Exported as `other` -->
[](){ #alternate-other-name _label="other" }
# My Other Heading
```

### Docs
When enabled, each source page is exported as an `std:doc` object.
The name of the object is the same as the source file name without any file extension.

If `include_redirects` is `true` (the default) and the `mkdocs-redirects` plugin is enabled
then each redirect mapping will be exported as an additional `std:doc` object.

The optional `remap_doc_names` field is a dictionary mapping regex source patterns to regex
substitution templates. These can be used to modify the names of exported `std:doc` objects.
"""

from __future__ import annotations

import importlib.metadata
import re
import typing
from collections import defaultdict
from html.parser import HTMLParser
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from typing import Literal

import properdocs.config.config_options as opt
from markdown.extensions import Extension  # pyrefly: ignore[untyped-import]
from markdown.treeprocessors import Treeprocessor  # pyrefly: ignore[untyped-import]
from mkdocstrings import Inventory, InventoryItem
from properdocs.config.base import Config
from properdocs.plugins import BasePlugin, get_plugin_logger
from properdocs.structure.files import File, InclusionLevel

if typing.TYPE_CHECKING:
    import xml.etree.ElementTree as etree

    from jinja2 import Environment
    from markdown.core import Markdown  # pyrefly: ignore[untyped-import]
    from mkdocs_autorefs import AutorefsPlugin
    from mkdocs_redirects.plugin import RedirectPlugin
    from mkdocstrings import MkdocstringsPlugin
    from properdocs.config.defaults import ProperDocsConfig
    from properdocs.structure.files import Files
    from properdocs.structure.pages import Page

# log = logging.getLogger("properdocs.plugins.intersphinx_compat")
PLUGIN_KEY = "intersphinx_compat"
log = get_plugin_logger(PLUGIN_KEY)


def on_config(config: ProperDocsConfig) -> None:
    config.plugins[PLUGIN_KEY] = IntersphinxCompatPlugin()


class IntersphinxCompatConfig(Config):
    roles: list[Literal["label", "doc"]] = opt.ListOfItems(opt.Choice(["label", "doc"]))  # type: ignore[bad-assignment]
    label_attr: str = opt.Type(str, default="_label")  # type: ignore[bad-assignment]
    include_redirects: bool = opt.Type(bool, default=True)  # type: ignore[bad-assignment]
    remap_doc_names: dict[str, str] = opt.DictOfItems(opt.Type(str), default={})  # type: ignore[bad-assignment]
    package: str | None = opt.Optional(opt.Type(str))  # type: ignore[bad-assignment]
    strip_html: bool = opt.Type(bool, default=True)  # type: ignore[bad-assignment]


class IntersphinxCompatPlugin(BasePlugin[IntersphinxCompatConfig]):
    def __init__(self):
        super().__init__()

        self._autorefs: AutorefsPlugin | None = None
        self._redirects: RedirectPlugin | None = None

        # Processed labels ready to be exported to intersphinx
        # {label_name: (url, title)}
        self._labels: dict[str, tuple[str, str | None]] = {}
        # Pending label names that need to be resolved to corresponding anchors
        # [(anchor_name, label_name)]
        self._pending_labels: list[tuple[str, str]] = []

    def on_config(self, config: ProperDocsConfig) -> None:
        self.load_config(config.extra.get(PLUGIN_KEY, {}))

        self._autorefs = config.plugins.get("autorefs")
        if self.config.include_redirects:
            self._redirects = config.plugins.get("redirects")

        if not self._autorefs and "label" in self.config.roles:
            log.warning("Skipping exporting `std:label` intersphinx objects: autorefs plugin not found")

        config.markdown_extensions.append(StdLabelExtension(self))  # type:ignore[invalid-argument-type]

    # After page markdown is parsed but before `on_env`
    def on_page_content(self, html: str, /, *, page: Page, config: ProperDocsConfig, files: Files):
        if self._autorefs:
            self._process_pending_labels(page, self._autorefs)

    # This event is the latest point before mkdocstrings finalizes the inventory
    def on_env(self, env: Environment, /, *, config: ProperDocsConfig, files: Files) -> Environment | None:
        mkdocstrings = typing.cast("MkdocstringsPlugin | None", config.plugins.get("mkdocstrings"))
        if not mkdocstrings:
            log.warning("Skipping intersphinx inventory patch: mkdocstrings plugin not found")
            return

        inventory = MultiInventory(mkdocstrings.handlers.inventory)
        mkdocstrings.handlers.inventory = inventory

        if self.config.package:
            self._set_version(self.config.package, inventory)

        if "doc" in self.config.roles:
            self._register_docs(files, inventory)

        if "label" in self.config.roles:
            self._register_labels(inventory)

    def _process_pending_labels(self, page: Page, autorefs: AutorefsPlugin) -> None:
        """Resolve label names found in `page` into full label items."""
        for anchor, label in self._pending_labels:
            if label in self._labels:
                log.warning(f"Existing intersphinx label with the same name found for label '{label}'")

            try:
                urls, _ = autorefs._get_urls(anchor)
            except KeyError:
                log.warning(f"No corresponding anchor found for label {label}")
                continue

            for url in urls:
                base, _, _ = url.partition("#")
                if base == page.url:
                    title = autorefs._title_map.get(url)
                    self._labels[label] = (url, title)
                    break
            else:
                log.warning(f"No corresponding anchor found in current page for label {label}")

        self._pending_labels.clear()

    def _set_version(self, package: str, inventory: Inventory) -> None:
        try:
            inventory.version = importlib.metadata.version(package)
            log.info(f"Set package version in intersphinx inventory to {inventory.version}")
        except PackageNotFoundError:
            log.warning(f"Unable to determine package version: package `{package}` is not installed")

    def _register_labels(self, inventory: Inventory) -> None:
        for name, (url, title) in self._labels.items():
            if title and self.config.strip_html:
                title = strip_html(title)
            inventory.register(name, "std", "label", url, dispname=title)

        log.info(f"Registered {len(self._labels)} 'std:label' objects to intersphinx inventory")

    def _register_docs(self, files: Files, inventory: Inventory) -> None:
        """Register all files in `files` as `std:doc` items to the given `inventory`."""
        # Mapping of `file` -> `list of redirect URLs`
        redirects = defaultdict(list)
        # Get initial inventory size so we can report how many items we registered
        initial_len = len(inventory)

        if self._redirects:
            # Invert mapping from source plugin
            for old, new in self._redirects.redirects.items():
                redirects[new].append(old)

        for file in files:
            # Ignore explicitly excluded pages as well as anything that isn't an actual docs page
            # (this includes, e.g. SUMMARY.md)
            if not file.is_documentation_page() or file.inclusion == InclusionLevel.EXCLUDED:
                continue

            names = [
                str(Path(file.dest_uri).with_suffix("")),
                *[str(Path(r).with_suffix("")) for r in redirects.get(file.src_uri, ())],
            ]
            self._register_file(names, file, inventory)

        log.info(f"Registered {len(inventory) - initial_len} 'std:doc' objects to intersphinx inventory")

    def _register_file(self, names: list[str], file: File, inventory: Inventory) -> None:
        """Register `std:doc` items to `inventory` for the given `file`.

        Registers one entry for each item in `names` (typically the original file name plus any redirects).
        Applies any configured name remaps before registering.
        """
        dispname = typing.cast("str | None", file.page.title if file.page else None)
        if dispname and self.config.strip_html:
            dispname = strip_html(dispname)

        for name in names:
            for pattern, sub in self.config.remap_doc_names.items():
                if m := re.fullmatch(pattern, name):
                    name = m.expand(sub)

            inventory.register(name, "std", "doc", file.url, dispname=dispname)


class MultiInventory(Inventory):
    """Subclass of inventory that supports multiple objects with the same name.

    The default mkdocstrings inventory stores objects in a dictionary keyed by object name.
    This means that multiple items with the same name will conflict, even if they have different
    roles or domains. `MultiInventory` instead keys items by fully qualified `<domain>:<role>:<name>`,
    which allows multiple items with the same name to be registered simultaneously as long as
    they have different domains or roles.
    """

    def __init__(self, src: Inventory) -> None:
        super().__init__(project=src.project, version=src.version)

        for item in src.values():
            key = f"{item.domain}:{item.role}:{item.name}"
            self[key] = item

    def register(
        self,
        name: str,
        domain: str,
        role: str,
        uri: str,
        priority: int = 1,
        dispname: str | None = None,
    ) -> None:
        key = f"{domain}:{role}:{name}"
        self[key] = InventoryItem(
            name=name,
            domain=domain,
            role=role,
            uri=uri,
            priority=priority,
            dispname=dispname,
        )


class StdLabelExtension(Extension):
    """Markdown extension that finds tagged labels in source files."""

    def __init__(self, plugin: IntersphinxCompatPlugin):
        super().__init__()
        self.plugin = plugin

    def extendMarkdown(self, md: Markdown) -> None:
        md.treeprocessors.register(StdLabelTreeProcessor(self.plugin, md), "intersphinx_labels", 1)


class StdLabelTreeProcessor(Treeprocessor):
    """Markdown tree processor that finds tagged labels in source files."""

    _HEADER_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}

    def __init__(self, plugin: IntersphinxCompatPlugin, md: Markdown):
        super().__init__(md)
        self.plugin = plugin
        self._fix_headers = False

    def run(self, root: etree.Element) -> None:
        for el in root:
            if (el_id := el.get("id")) and self.plugin.config.label_attr in el.attrib:
                self._fix_headers = True

                name = el.get(self.plugin.config.label_attr) or el_id
                self.plugin._pending_labels.append((el_id, name))

            # This is a hacky workaround for an issue with autorefs:
            # autorefs extracts link titles in the tree processor step, but certain substitutions
            # aren't applied until post processing.
            # This block ensures that text that may be used in a label title is post-processed
            # before its extracted by autorefs.
            if self._fix_headers and el.text and el.tag in self._HEADER_TAGS:
                for pp in self.md.postprocessors:
                    el.text = pp.run(el.text)

            self.run(el)


def strip_html(text: str) -> str:
    class StripHtml(HTMLParser):
        text = ""

        def handle_data(self, data: str) -> None:
            self.text += data

    parser = StripHtml()
    parser.feed(text)
    parser.close()
    return parser.text
