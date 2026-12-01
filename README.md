# ASDF - Advanced Scientific Data Format

<!-- --8<-- [start:badges] -->
<p>
<a href="https://github.com/asdf-format/asdf/actions/workflows/ci.yml"><img src="https://github.com/asdf-format/asdf/actions/workflows/ci.yml/badge.svg" alt="CI"/></a>
<a href="https://asdf.readthedocs.io/en/latest/"><img src="https://readthedocs.org/projects/asdf/badge/?version=latest" alt="Documentation"/></a>
<a href="https://codecov.io/gh/asdf-format/asdf"><img src="https://codecov.io/gh/asdf-format/asdf/branch/main/graphs/badge.svg" alt="Coverage"/></a>
<!-- --8<-- [start:zenodo] -->
<a href="https://zenodo.org/badge/latestdoi/18112754"><img src="https://zenodo.org/badge/18112754.svg" alt="Zenodo"/></a>
<!-- # --8<-- [end:zenodo] -->
<a href="https://img.shields.io/pypi/l/asdf.svg"><img src="https://img.shields.io/pypi/l/asdf.svg" alt="License"/></a>
</p>
<!-- --8<-- [end:badges] -->

<!-- --8<-- [start:summary] -->
The **A**dvanced **S**cientific **D**ata **F**ormat (ASDF) is a next-generation interchange format for scientific data. This package contains the Python implementation of the ASDF specification. More information on the ASDF file format including the specification can be found [here](https://asdf-standard.readthedocs.io).

The ASDF format has the following features:

- Hierarchical and human-readable metadata in [YAML](http://yaml.org) format
- Efficient binary array storage with support for memory mapping and flexible compression.
- Content validation using schemas (using [JSON Schema](http://json-schema.org))
- Native and transparent support for most basic Python data types, with an extension API to add support for any custom Python object.
<!-- --8<-- [end:summary] -->

ASDF is under active development [on
github](https://github.com/asdf-format/asdf). More information on contributing can be found below.

## Usage

The [official documentation](http://asdf.readthedocs.io/en/latest) contains usage examples for a number of different use cases.

For help getting started, see:

- [Creating a file](https://www.asdf-format.org/projects/asdf/en/latest/overview.html#creating-files)
- [Reading a file](https://www.asdf-format.org/projects/asdf/en/latest/overview.html#reading-files)

### Extending ASDF

Out of the box, the `asdf` package automatically serializes and deserializes native Python types.
For information on extending `asdf` to support custom user types, see *[Extending ASDF](http://asdf.readthedocs.io/en/latest/#extending-asdf)*.

## Installation

<!-- --8<-- [start:pip-install] -->
Stable releases of the ASDF Python package are registered [at PyPi](https://pypi.python.org/pypi/asdf). The latest stable version can be installed using `pip`:

    $ pip install asdf

<!-- --8<-- [end:pip-install] -->
<!-- --8<-- [start:source-install] -->

The latest development version of ASDF is available from the `main` branch [on github](https://github.com/asdf-format/asdf). To clone the project:

    $ git clone https://github.com/asdf-format/asdf

To install:

    $ cd asdf
    $ pip install .

To install in [development mode](https://packaging.python.org/tutorials/distributing-packages/#working-in-development-mode):

    $ pip install -e .
<!-- --8<-- [end:source-install] -->

## Testing

<!-- --8<-- [start:testing] -->
To install the test dependencies from a source checkout of the repository:

    $ pip install -e ".[tests]"

To run the unit tests from a source checkout of the repository:

    $ pytest

It is also possible to run the test suite from an installed version of the package.

    $ pip install "asdf[tests]"
    $ pytest --pyargs asdf

It is also possible to run the tests using [nox](https://nox.thea.codes/).

    $ pip install nox

To list all available sessions:

    $ nox -l

To run a specific session:

    $ nox -s "core-3.12"  # Run core ASDF tests in Python 3.12

Groups of sessions can also be specified by tag:

    $ nox -t downstream  # Run all downstream sessions

<!-- --8<-- [end:testing] -->

## Documentation

More detailed documentation on this software package can be found [here](https://asdf.readthedocs.io).

More information on the ASDF file format itself can be found [here](https://asdf-standard.readthedocs.io).

> If you are looking for the **A**daptable **S**eismic **D**ata **F**ormat, information can be found [here](https://seismic-data.org/).

## License

ASDF is licensed under a BSD 3-clause style license. See [LICENSE](https://github.com/asdf-format/asdf/blob/main/LICENSE) for the [licenses folder](https://github.com/asdf-format/asdf/tree/main/licenses) for licenses for any included software.

## Contributing

We welcome feedback and contributions to the project. Contributions of code, documentation, or general feedback are all appreciated. Please follow the [contributing guidelines](https://github.com/asdf-format/asdf/blob/main/CONTRIBUTING.rst) to submit an issue or a pull request.

We strive to provide a welcoming community to all of our users by abiding to the [Code of Conduct](https://github.com/asdf-format/asdf?tab=coc-ov-file).
