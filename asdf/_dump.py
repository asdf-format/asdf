from __future__ import annotations

from io import BytesIO
from typing import TYPE_CHECKING, Any

from asdf._asdf import AsdfFile, open_asdf
from asdf.util import NOT_SET

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from asdf.extension import ExtensionLike
    from asdf.tags.core import AsdfObject
    from asdf.typing import ArrayStorage, Compression, FileLike, TreeKey

__all__ = ["dump", "dumps", "load", "loads"]


def dump(
    tree: Mapping[TreeKey, Any] | AsdfFile,
    fp: FileLike,
    *,
    version: str | None = None,
    extensions: ExtensionLike | Sequence[ExtensionLike] | None = None,
    all_array_storage: ArrayStorage | NOT_SET = NOT_SET,
    all_array_compression: Compression | NOT_SET = NOT_SET,
    compression_kwargs: dict[str, Any] | NOT_SET = NOT_SET,
    pad_blocks: bool | float = False,
    custom_schema: str | None = None,
    write_checksums: bool = True,
) -> None:
    """
    Write a tree to an ASDF file.

    Parameters
    ----------
    tree :
        The tree to dump.

    fp : str or file-like object
        A file-like object to write the ASDF data to.

    version :
        Version of the ASDF core schemas to use.  If not specified, the default
        version will be used.

    extensions :
        Additional extensions to use when reading and writing the file.
        May be an extension or list of extensions.

    all_array_storage : string, optional
        If provided, override the array storage type of all blocks.

    all_array_compression : string, optional
        If provided, override the array compression type of all blocks.

    compression_kwargs : dict, optional
        If provided, override the compression parameters of all blocks.

    pad_blocks :
        If provided, pad all blocks to the nearest multiple of the block size.

    custom_schema :
        Path to a custom schema file that will be used for a secondary
        validation pass. This can be used to ensure that particular ASDF
        files follow custom conventions beyond those enforced by the
        specification.

    write_checksums:
        Compute and write block checksums to the file.
    """
    AsdfFile(tree, custom_schema=custom_schema, extensions=extensions).write_to(
        fp,
        version=version,
        all_array_storage=all_array_storage,
        all_array_compression=all_array_compression,
        compression_kwargs=compression_kwargs,
        pad_blocks=pad_blocks,
        write_checksums=write_checksums,
    )


def dumps(
    tree: Mapping[TreeKey, Any] | AsdfFile,
    *,
    version: str | None = None,
    extensions: ExtensionLike | Sequence[ExtensionLike] | None = None,
    all_array_storage: ArrayStorage | NOT_SET = NOT_SET,
    all_array_compression: Compression | NOT_SET = NOT_SET,
    compression_kwargs: dict[str, Any] | NOT_SET = NOT_SET,
    pad_blocks: bool | float = False,
    custom_schema: str | None = None,
    write_checksums: bool = True,
) -> bytes:
    """
    Write tree to a string.

    Parameters
    ----------
    tree :
        The tree to dump.

    version :
        Version of the ASDF core schemas to use.  If not specified, the default
        version will be used.

    extensions :
        Additional extensions to use when reading and writing the file.
        May be an extension or list of extensions.

    all_array_storage : string, optional
        If provided, override the array storage type of all blocks.

    all_array_compression : string, optional
        If provided, override the array compression type of all blocks.

    compression_kwargs : dict, optional
        If provided, override the compression parameters of all blocks.

    pad_blocks :
        If provided, pad all blocks to the nearest multiple of the block size.

    custom_schema :
        Path to a custom schema file that will be used for a secondary
        validation pass. This can be used to ensure that particular ASDF
        files follow custom conventions beyond those enforced by the
        specification.

    write_checksums:
        Compute and write block checksums to the file.

    Returns
    -------
    :
        The ASDF data as a string.
    """
    buff = BytesIO()
    dump(
        tree,
        buff,
        version=version,
        extensions=extensions,
        all_array_storage=all_array_storage,
        all_array_compression=all_array_compression,
        compression_kwargs=compression_kwargs,
        pad_blocks=pad_blocks,
        custom_schema=custom_schema,
        write_checksums=write_checksums,
    )
    return buff.getvalue()


def load(
    fp: FileLike,
    *,
    uri: str | None = None,
    validate_checksums: bool = False,
    extensions: ExtensionLike | Sequence[ExtensionLike] | None = None,
    custom_schema: str | None = None,
) -> AsdfObject:
    """
    Load the ASDF tree from a file-like object.

    Parameters
    ----------
    fp : str or file-like object
        A file-like object to read the ASDF data from.

    uri :
        The URI for this ASDF file.  Used to resolve relative
        references against.  If not provided, will be
        automatically determined from the associated file object,
        if possible and if created from [`asdf.open`][].

    validate_checksums :
        If `True`, validate the blocks against their checksums.

    extensions :
        Additional extensions to use when reading and writing the file.
        May be an extension or list of extensions.

    custom_schema :
        Path to a custom schema file that will be used for a secondary
        validation pass. This can be used to ensure that particular ASDF
        files follow custom conventions beyond those enforced by the
        specification.

    Returns
    -------
    object:
        The ASDF tree.
    """
    with open_asdf(
        fp,
        lazy_load=False,
        memmap=False,
        lazy_tree=False,
        uri=uri,
        validate_checksums=validate_checksums,
        extensions=extensions,
        custom_schema=custom_schema,
    ) as af:
        return af.tree


def loads(
    asdf_string: bytes,
    *,
    uri: str | None = None,
    validate_checksums: bool = False,
    extensions: ExtensionLike | Sequence[ExtensionLike] | None = None,
    custom_schema: str | None = None,
) -> AsdfObject:
    """
    Load the ASDF tree from a string..

    Parameters
    ----------
    asdf_string :
        A string containing ASDF data.

    uri :
        The URI for this ASDF file.  Used to resolve relative
        references against.  If not provided, will be
        automatically determined from the associated file object,
        if possible and if created from [`asdf.open`][].

    validate_checksums :
        If `True`, validate the blocks against their checksums.

    extensions :
        Additional extensions to use when reading and writing the file.
        May be an extension or list of extensions.

    custom_schema :
        Path to a custom schema file that will be used for a secondary
        validation pass. This can be used to ensure that particular ASDF
        files follow custom conventions beyond those enforced by the
        specification.

    Returns
    -------
    object:
        The ASDF tree.
    """

    return load(
        BytesIO(asdf_string),
        uri=uri,
        validate_checksums=validate_checksums,
        extensions=extensions,
        custom_schema=custom_schema,
    )
