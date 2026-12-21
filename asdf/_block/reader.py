from __future__ import annotations

import typing
import warnings
import weakref
from typing import TYPE_CHECKING

from asdf import constants
from asdf.exceptions import AsdfBlockIndexWarning, AsdfWarning, DelimiterNotFoundError

from . import io as bio
from .exceptions import BlockIndexError

if TYPE_CHECKING:
    from collections.abc import Iterable

    from asdf._block.io import BlockHeader
    from asdf.extension import ExtensionProxy
    from asdf.generic_io import GenericFile
    from asdf.typing import BlockDataCallback, ByteArray1D


class ReadBlock:
    """
    Represents an ASDF block read from a file.
    """

    def __init__(
        self,
        offset: int | None,
        fd: GenericFile,
        memmap: bool,
        lazy_load: bool,
        validate_checksum: bool,
        header: BlockHeader | None = None,
        data_offset: int | None = None,
        data: ByteArray1D | BlockDataCallback | None = None,
        extensions: Iterable[ExtensionProxy] | None = None,
    ):
        self.offset: int | None = offset  # after block magic bytes
        self._fd = weakref.ref(fd)
        self._header = header
        self.data_offset: int | None = data_offset
        self._data = data
        self._cached_data = None
        self.memmap: bool = memmap
        self.lazy_load: bool = lazy_load
        self.validate_checksum: bool = validate_checksum
        self._extensions = extensions
        if not lazy_load:
            self.load()

    @property
    def extensions(self) -> Iterable[ExtensionProxy] | None:
        return self._extensions

    @extensions.setter
    def extensions(self, extensions: Iterable[ExtensionProxy] | None) -> None:
        self._extensions = extensions

    def close(self) -> None:
        self._cached_data = None

    @property
    def loaded(self) -> bool:
        return self._data is not None

    def load(self) -> None:
        """
        Load the block data (if it is not already loaded).

        Raises
        ------
        OSError
            If attempting to load from a closed file.
        """
        if self.loaded:
            return
        fd = self._fd()
        if fd is None or fd.is_closed():
            msg = "Attempt to load block from closed file"
            raise OSError(msg)
        position = fd.tell()
        _, self._header, self.data_offset, self._data = bio.read_block(
            fd,
            self.validate_checksum,
            offset=self.offset,
            memmap=self.memmap,
            lazy_load=self.lazy_load,
            extensions=self._extensions,
        )
        fd.seek(position)

    @property
    def data(self) -> ByteArray1D:
        """
        Read, parse and return data for an ASDF block.

        Returns
        -------
        data : ndarray
            A one-dimensional ndarray of dtype uint8 read from an ASDF block
        """
        if not self.loaded:
            self.load()
        if callable(self._data):
            data = self._data()
        else:
            data = self._data

        return typing.cast("ByteArray1D", data)

    @property
    def cached_data(self) -> ByteArray1D:
        """
        Return cached data for an ASDF block.

        The first time this is called it may read data from the file
        (if lazy loaded). Subsequent calls will return the same
        ndarray.
        """
        if self._cached_data is None:
            self._cached_data = self.data
        return self._cached_data

    @property
    def header(self) -> BlockHeader:
        """
        Get the block header. For a lazy loaded block the first time
        this is called the header will be read from the file and
        cached.

        Returns
        -------
        header : dict
            Dictionary containing the read ASDF header.
        """
        if not self.loaded:
            self.load()
        return typing.cast("BlockHeader", self._header)


def _read_blocks_serially(
    fd: GenericFile,
    memmap: bool = False,
    lazy_load: bool = False,
    validate_checksums: bool = False,
    after_magic: bool = False,
    extensions: Iterable[ExtensionProxy] | None = None,
) -> list[ReadBlock]:
    """
    Read blocks serially from a file without looking for a block index.

    For parameter and return value descriptions see `read_blocks`.
    """
    blocks = []
    magic_len = len(constants.BLOCK_MAGIC)

    if not after_magic:
        # seek until the first magic is found
        try:
            fd.seek_until(b"(" + constants.BLOCK_MAGIC + b")", magic_len)
        except DelimiterNotFoundError:
            return blocks
        after_magic = True

    buff = constants.BLOCK_MAGIC
    while buff == constants.BLOCK_MAGIC:
        # read the block
        offset, header, data_offset, data = bio.read_block(
            fd, validate_checksums, memmap=memmap, lazy_load=lazy_load, extensions=extensions
        )
        blocks.append(
            ReadBlock(
                offset,
                fd,
                memmap,
                lazy_load,
                validate_checksums,
                header=header,
                data_offset=data_offset,
                data=data,
                extensions=extensions,
            )
        )
        if blocks[-1].header["flags"] & constants.BLOCK_FLAG_STREAMED:
            # a file can only have 1 streamed block and it must be at the end so we
            # can stop looking for more blocks
            return blocks

        # check for the next block
        buff = fd.read(magic_len)

    # check remaining bytes
    if buff == constants.INDEX_HEADER[: len(buff)]:
        # remaining bytes are the start of the block index
        return blocks
    if buff == b"\0" * len(buff):
        # remaining bytes are null
        return blocks
    msg = f"Read invalid bytes {buff!r} after blocks, your file might be corrupt"
    warnings.warn(msg, AsdfWarning)
    return blocks


def read_blocks(
    fd: GenericFile,
    memmap: bool = False,
    lazy_load: bool = False,
    validate_checksums: bool = False,
    after_magic: bool = False,
    extensions: Iterable[ExtensionProxy] | None = None,
) -> list[ReadBlock]:
    """
    Read a sequence of ASDF blocks from a file.

    If the file is seekable (and lazy_load is False) an attempt will
    made to find, read and parse a block index. If this fails, the
    blocks will be read serially. If parsing the block index
    succeeds, the first first and last blocks will be read (to
    confirm that those portions of the index are correct). All
    other blocks will not be read until they are accessed.

    Parameters
    ----------
    fd : file or generic_io.GenericIO
        File to read. Reading will start at the current position.

    memmap : bool, optional, default False
        If true, memory map block data.

    lazy_load : bool, optional, default False
        If true, block data will be a callable that when executed
        will return the block data. See the ``lazy_load`` argument
        to ``asdf._block.io.read_block`` for more details.

    validate_checksums : bool, optional, default False
        When reading blocks compute the block data checksum and
        compare it to the checksum read from the block header.
        Note that this comparison will occur when the data is
        accessed if ``lazy_load`` was set to True.

    after_magic : bool, optional, default False
        If True don't expect block magic bytes for the first block
        read from the file.

    Returns
    -------

    read_blocks : list of ReadBlock
        A list of ReadBlock instances.

    Raises
    ------
    OSError
        Invalid bytes encountered while reading blocks.

    ValueError
        A read block has an invalid checksum.
    """
    if not lazy_load or not fd.seekable():
        # load all blocks serially
        return _read_blocks_serially(fd, memmap, lazy_load, validate_checksums, after_magic, extensions=extensions)

    # store starting offset
    starting_offset = fd.tell()
    magic_len = len(constants.BLOCK_MAGIC)

    # we should be at the first block, have no blocks, or have padding
    if not after_magic:
        # seek until the first magic is found
        try:
            fd.seek_until(b"(" + constants.BLOCK_MAGIC + b")", magic_len)
        except DelimiterNotFoundError:
            fd.seek(starting_offset)
            return []
    first_block_offset = fd.tell() - magic_len

    # try to find block index
    index_offset = bio.find_block_index(fd, starting_offset)
    if index_offset is None:
        # if failed, load all blocks serially
        fd.seek(starting_offset)
        return _read_blocks_serially(fd, memmap, lazy_load, validate_checksums, after_magic, extensions=extensions)

    # setup empty blocks
    try:
        block_index = bio.read_block_index(fd, index_offset)
    except BlockIndexError as e:
        # failed to read block index, fall back to serial reading
        msg = f"Failed to read block index, falling back to serial reading: {e!s}"
        warnings.warn(msg, AsdfBlockIndexWarning)
        fd.seek(starting_offset)
        return _read_blocks_serially(fd, memmap, lazy_load, validate_checksums, after_magic, extensions=extensions)

    # index says no blocks but we found block magic above, this so the index is wrong
    if not len(block_index):
        msg = "Invalid block index contents, no offsets, falling back to serial reading"
        warnings.warn(msg, AsdfBlockIndexWarning)
        fd.seek(starting_offset)
        return _read_blocks_serially(fd, memmap, lazy_load, validate_checksums, after_magic, extensions=extensions)

    # check that the offset for the first block matches
    if block_index[0] != first_block_offset:
        msg = "Invalid block index contents for block 0, falling back to serial reading"
        warnings.warn(msg, AsdfBlockIndexWarning)
        fd.seek(starting_offset)
        return _read_blocks_serially(fd, memmap, lazy_load, after_magic, extensions=extensions)

    # skip magic for each block
    return [
        ReadBlock(
            offset + magic_len if offset is not None else None,
            fd,
            memmap,
            lazy_load,
            validate_checksums,
            extensions=extensions,
        )
        for offset in block_index
    ]
