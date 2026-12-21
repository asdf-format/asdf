# Release Cycle and Major Dependency Support Policy { _label="release_and_support" }

This document describes a general plan for releasing the asdf library, along with how long we intend to support each release. Moreover, it also describes our policy for how long we plan to support versions of CPython and NumPy. Note that this is a living document, and may be updated at any time.

## Backwards Compatibility and Semantic Versioning { _label="backwards_compatibility" }

We will maintain a backwards compatible API for all minor and patch versions. Any breaking API changes will only be included in major releases (where the major version number will be increased). We follow [Semantic Versioning](https://semver.org/).

## Release Cycle { _label="release_cycle" }

As asdf is still under active development, it will continue to be developed on a rolling release cycle. This means that asdf will not have a fixed release schedule, but rather will be released as needed.

## Dependency Support Policy { _label="dependency_support_policy" }

As a scientific Python library, we follow [SPEC 0](https://scientific-python.org/specs/spec-0000/).
