import os
import pytest


from image_processor import parse_s3_record


def make_record(key, bucket="cloudsnap-uploaded"):
    return {"s3": {"bucket": {"name": bucket}, "object": {"key": key}}}


@pytest.mark.parametrize("event_key, expected_key, expected_file", [
    ("uploads/erik/my+photo.jpg",   "uploads/erik/my photo.jpg", "my photo.jpg"),
    ("uploads/erik/a%2Bb.jpg",      "uploads/erik/a+b.jpg",      "a+b.jpg"),
    ("uploads/erik/caf%C3%A9.jpg",  "uploads/erik/café.jpg",     "café.jpg"),
    ("uploads/erik/plain.png",      "uploads/erik/plain.png",    "plain.png"),
])
def test_parse_s3_record_decodes_key(event_key, expected_key, expected_file):
    bucket, key, username, file_name = parse_s3_record(make_record(event_key))
    assert bucket == "cloudsnap-uploaded"
    assert key == expected_key
    assert username == "erik"
    assert file_name == expected_file


def test_parse_s3_record_rejects_unexpected_key():
    with pytest.raises(ValueError):
        parse_s3_record(make_record("random/file.jpg"))