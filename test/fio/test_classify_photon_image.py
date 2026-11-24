"""Point PTU files can carry image-header position tags without being images."""

import struct

from chisurf.plugins.core.formats.classify import classify, is_photon_image


def _ptu(path, tags):
    with path.open("wb") as f:
        f.write(b"PQTTTR\0\0" + b"1.0\0\0\0\0\0")
        for name, value in [*tags, ("Header_End", 0)]:
            f.write(struct.pack("<32siIq", name.encode(), -1, 0x10000008, value))


def test_point_measurement_with_image_header_position_is_a_photon_stream(tmp_path):
    path = tmp_path / "H2O.ptu"
    _ptu(path, [("ImgHdr_Dimensions", 1), ("ImgHdr_Ident", 6), ("ImgHdr_X0", 20)])
    assert not is_photon_image(path)
    assert classify(path) == "photons"


def test_image_geometry_is_recognized(tmp_path):
    path = tmp_path / "scan.ptu"
    _ptu(path, [("ImgHdr_Dimensions", 2), ("ImgHdr_PixX", 64), ("ImgHdr_PixY", 64)])
    assert is_photon_image(path)
    assert classify(path) == "image"
