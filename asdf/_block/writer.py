from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

from asdf import constants

from . import io as bio

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from asdf._block.io import BlockHeader
    from asdf.extension import ExtensionProxy
    from asdf.generic_io import GenericFile
    from asdf.typing import ArrayCallback, ByteArray1D, Compression, NDArray


class WriteBlock:
    """
    Data and compression options needed to write an ASDF block.
    """

    _uri: str | None = None

    def __init__(
        self,
        data: NDArray | ArrayCallback | None,
        compression: Compression = None,
        compression_kwargs: dict[str, Any] | None = None,
    ):
        self._data = data
        self.compression: Compression = compression
        self.compression_kwargs: dict[str, Any] | None = compression_kwargs

    @property
    def data(self) -> NDArray | None:
        if callable(self._data):
            return self._data()
        return self._data

    @property
    def data_bytes(self) -> ByteArray1D:
        data = self.data
        if data is not None:
            return np.ndarray(-1, np.uint8, data.ravel(order="K").data)
        return np.ndarray(0, np.uint8)


def write_blocks(
    fd: GenericFile,
    blocks: Sequence[WriteBlock],
    padding: bool | float | None = False,
    streamed_block: WriteBlock | None = None,
    write_index: bool = True,
    write_checksums: bool = True,
    extensions: Iterable[ExtensionProxy] | None = None,
) -> tuple[list[int | None], list[BlockHeader]]:
    """
    Write a list of WriteBlocks to a file

    Parameters
    ----------
    fd : file or generic_io.GenericIO
        File to write to. Writing will start at the current position.

    blocks : list of WriteBlock
        List of WriteBlock instances used to get the data and options
        to write to each ASDF block.

    padding : bool or float, optional, default False
        If False, add no padding bytes between blocks. If True
        add some default amount of padding. If a float, add
        a number of padding bytes based off a ratio of the data
        size.
        See ``asdf._block.io.write_block`` ``padding`` argument for
        more details.

    streamed_block : WriteBlock, optional
        If provided (not None) include this WriteBlock as
        the final block in the file and mark it as a streamed
        block.

    write_index : bool, optional, default True
        If True, include a block index at the end of the file.
        If a streamed_block is provided (or the file is not
        seekable) no block index will be written.

    write_checksums: bool, optional
        Compute and write block checksums to the file.

    Returns
    -------
    offsets : list of int
        Byte offsets (from the start of the file) where each
        block was written (this is the start of the block magic
        bytes for each block). This list includes the offset of
        the streamed_block if it was provided.
        If the file written to is not seekable these offsets
        will all be None.

    headers : list of dict
        Headers written for each block (including the streamed_block
        if it was provided).
    """
    # some non-seekable files return a valid `tell` result
    # others can raise an exception, others might always
    # return 0. See relevant issues:
    # https://github.com/asdf-format/asdf/issues/1545
    # https://github.com/asdf-format/asdf/issues/1552
    # https://github.com/asdf-format/asdf/issues/1542
    # to enable writing a block index for all valid files
    # we will wrap tell to return None on an error

    def tell() -> int | None:
        try:
            return fd.tell()
        except OSError:
            return None

    offsets: list[int | None] = []
    headers = []
    for blk in blocks:
        offsets.append(tell())
        fd.write(constants.BLOCK_MAGIC)
        headers.append(
            bio.write_block(
                fd,
                blk.data_bytes,
                compression_kwargs=blk.compression_kwargs,
                padding=padding,
                compression=blk.compression,
                write_checksum=write_checksums,
                extensions=extensions,
            )
        )
    if streamed_block is not None:
        offsets.append(tell())
        fd.write(constants.BLOCK_MAGIC)
        headers.append(bio.write_block(fd, streamed_block.data_bytes, stream=True, write_checksum=write_checksums))

    # os.pipe on windows returns a file-like object
    # that reports as seekable but tell always returns 0
    # https://github.com/asdf-format/asdf/issues/1545
    # when all offsets are 0 replace them with all Nones
    if all(o == 0 for o in offsets):
        offsets = [None for _ in offsets]

    # only write a block index if all conditions are met
    if streamed_block is None and write_index and len(offsets) and all(o is not None for o in offsets):
        bio.write_block_index(fd, offsets)
    return offsets, headers
