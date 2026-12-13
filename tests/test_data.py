import pytest

from mote_film import data


def put(root, path, content):
    file = root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(content.encode())


@pytest.fixture
def root(tmp_path):
    """Two film sources and two digital sources, two photos each, all in the manifest."""
    for label, source in [
        ("film", "lab_a"),
        ("film", "lab_b"),
        ("digital", "cam_a"),
        ("digital", "cam_b"),
    ]:
        put(tmp_path, f"data/{label}/{source}/1.jpg", f"{source} one")
        put(tmp_path, f"data/{label}/{source}/roll/2.JPG", f"{source} two")
        data.add_photos(tmp_path, f"data/{label}/{source}", "own photos")
    return tmp_path


def manifest(root):
    return data.read_rows(root / data.MANIFEST)


def test_add_lists_label_source_and_licence_from_the_folder(root):
    rows = manifest(root)

    assert len(rows) == 8
    assert rows[0] == {
        "path": "data/film/lab_a/1.jpg",
        "label": "film",
        "source": "lab_a",
        "licence": "own photos",
        "sha256": rows[0]["sha256"],
    }
    assert len(rows[0]["sha256"]) == 64
    assert rows[1]["path"] == "data/film/lab_a/roll/2.JPG"


def test_add_skips_files_that_are_not_photos(root):
    put(root, "data/film/lab_c/Info_HD.txt", "scanner notes")
    put(root, "data/film/lab_c/3.heic", "lab_c three")

    assert data.add_photos(root, "data/film/lab_c", "own photos") == 1


def test_adding_the_same_folder_twice_adds_nothing(root):
    assert data.add_photos(root, "data/film/lab_a", "own photos") == 0
    assert len(manifest(root)) == 8


def test_add_refuses_a_duplicate_photo_and_adds_nothing(root):
    put(root, "data/film/lab_c/new.jpg", "brand new")
    put(root, "data/film/lab_c/copy.jpg", "lab_a one")

    with pytest.raises(data.DataError, match="same photo as data/film/lab_a/1.jpg"):
        data.add_photos(root, "data/film/lab_c", "own photos")

    assert len(manifest(root)) == 8


def test_add_refuses_a_duplicate_inside_the_same_folder(root):
    put(root, "data/film/lab_c/a.jpg", "twin")
    put(root, "data/film/lab_c/b.jpg", "twin")

    with pytest.raises(data.DataError, match="duplicates"):
        data.add_photos(root, "data/film/lab_c", "own photos")


@pytest.mark.parametrize("folder", ["data/film", "data/slides/lab_a", "elsewhere/film/lab_a", ".."])
def test_add_refuses_a_folder_that_is_not_data_label_source(root, folder):
    with pytest.raises(data.DataError, match="expected a folder like"):
        data.add_photos(root, folder, "own photos")


def test_add_refuses_an_empty_licence(root):
    with pytest.raises(data.DataError, match="licence"):
        data.add_photos(root, "data/film/lab_a", " ")


def test_add_refuses_one_source_under_both_labels(root):
    put(root, "data/digital/lab_a/x.jpg", "digital from lab_a")

    with pytest.raises(data.DataError, match="other label"):
        data.add_photos(root, "data/digital/lab_a", "own photos")


def test_no_source_is_on_both_sides_of_the_split(root):
    data.split(root, ["lab_b", "cam_b"])

    exam = data.read_rows(root / data.EXAM)
    train = data.train_rows(root)

    assert {row["source"] for row in exam} == {"lab_b", "cam_b"}
    assert {row["source"] for row in train} == {"lab_a", "cam_a"}
    assert not {row["path"] for row in exam} & {row["path"] for row in train}
    assert len(exam) + len(train) == len(manifest(root))


def test_the_exam_cannot_be_split_again(root):
    data.split(root, ["lab_b", "cam_b"])
    before = (root / data.EXAM).read_bytes()

    with pytest.raises(data.DataError, match="frozen"):
        data.split(root, ["lab_a", "cam_a"])

    assert (root / data.EXAM).read_bytes() == before


def test_photos_cannot_be_added_to_an_exam_source(root):
    data.split(root, ["lab_b", "cam_b"])
    put(root, "data/film/lab_b/late.jpg", "late arrival")

    with pytest.raises(data.DataError, match="frozen"):
        data.add_photos(root, "data/film/lab_b", "own photos")


def test_a_source_added_after_the_split_goes_to_training(root):
    data.split(root, ["lab_b", "cam_b"])
    before = (root / data.EXAM).read_bytes()
    put(root, "data/film/lab_c/3.jpg", "lab_c three")

    data.add_photos(root, "data/film/lab_c", "own photos")

    assert "lab_c" in {row["source"] for row in data.train_rows(root)}
    assert (root / data.EXAM).read_bytes() == before


def test_training_rows_are_refused_until_an_exam_exists(root):
    with pytest.raises(data.DataError, match="no exam yet"):
        data.train_rows(root)


def test_split_refuses_a_source_that_is_not_in_the_manifest(root):
    with pytest.raises(data.DataError, match="not in the manifest: lab_z"):
        data.split(root, ["lab_z", "cam_b"])


@pytest.mark.parametrize(
    ("sources", "message"),
    [
        (["lab_b"], "exam would have no digital"),
        (["lab_a", "lab_b", "cam_b"], "training would have no film"),
    ],
)
def test_split_needs_both_labels_on_both_sides(root, sources, message):
    with pytest.raises(data.DataError, match=message):
        data.split(root, sources)

    assert not (root / data.EXAM).exists()


def test_stats_counts_per_label_and_per_split(root):
    put(root, "data/film/lab_c/3.jpg", "lab_c three")
    data.add_photos(root, "data/film/lab_c", "own photos")
    data.split(root, ["lab_b", "cam_b"])

    assert data.stats(root).splitlines() == [
        "label       train   exam  total",
        "film            3      2      5",
        "digital         2      2      4",
        "total           5      4      9",
        "",
        "label     source split   photos",
        "film      lab_b  exam         2",
        "film      lab_a  train        2",
        "film      lab_c  train        1",
        "digital   cam_b  exam         2",
        "digital   cam_a  train        2",
    ]


def test_stats_says_when_there_is_no_exam_yet(root):
    assert "No exam yet" in data.stats(root)


def test_stats_refuses_an_exam_that_disagrees_with_the_manifest(root):
    data.split(root, ["lab_b", "cam_b"])
    rows = [row for row in manifest(root) if row["path"] != "data/film/lab_b/1.jpg"]
    data.write_rows(root / data.MANIFEST, rows)

    with pytest.raises(data.DataError, match="disagree"):
        data.stats(root)


def test_data_may_be_a_symlink_to_another_disk(tmp_path):
    put(tmp_path, "disk/film/lab_a/1.jpg", "one")
    (tmp_path / "project").mkdir()
    (tmp_path / "project/data").symlink_to(tmp_path / "disk")

    assert data.add_photos(tmp_path / "project", "data/film/lab_a", "own photos") == 1
