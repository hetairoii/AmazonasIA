import datetime

from src.analityc.storage.models import VisitFilters, VisitRecord


def _visit(**overrides):
    now = datetime.datetime(2026, 7, 15, 22, 30, 0, tzinfo=datetime.timezone.utc)
    defaults = dict(
        camera_id="1",
        started_at=now - datetime.timedelta(seconds=60),
        ended_at=now,
        dwell_seconds=60,
        gender="Hombre",
        age_range="26-35",
        source="exit_roi",
        track_id=1,
    )
    defaults.update(overrides)
    return VisitRecord(**defaults)


def test_insert_and_query_roundtrip(repo):
    repo.insert_visit(_visit())
    rows, total = repo.query_visits(VisitFilters(date_from="2026-07-15", date_to="2026-07-15"))
    assert total == 1
    assert rows[0]["gender"] == "Hombre"
    assert rows[0]["age_range"] == "26-35"
    assert rows[0]["classified"] == 1


def test_unknown_visit_is_not_classified(repo):
    repo.insert_visit(_visit(gender="Desconocido", age_range="Desconocido"))
    rows, total = repo.query_visits(VisitFilters(date_from="2026-07-15", date_to="2026-07-15"))
    assert total == 1
    assert rows[0]["classified"] == 0


def test_local_date_uses_report_timezone():
    # 22:30 UTC del 15 de julio -> America/Caracas (UTC-4) es 18:30 del
    # mismo dia. Si cayera cerca de medianoche UTC deberia cruzar de dia;
    # aqui verificamos que el calculo se hace en la zona configurada, no
    # simplemente truncando el ISO8601 en UTC.
    v = _visit()
    row = v.to_row()
    assert row["local_date"] == "2026-07-15"
    assert row["local_hour"] == 18


def test_date_range_filter_excludes_outside_range(repo):
    repo.insert_visit(_visit())  # 2026-07-15
    repo.insert_visit(_visit(
        started_at=datetime.datetime(2026, 7, 10, 12, 0, tzinfo=datetime.timezone.utc),
        ended_at=datetime.datetime(2026, 7, 10, 12, 1, tzinfo=datetime.timezone.utc),
    ))

    rows, total = repo.query_visits(VisitFilters(date_from="2026-07-15", date_to="2026-07-15"))
    assert total == 1

    rows, total = repo.query_visits(VisitFilters(date_from="2026-07-01", date_to="2026-07-31"))
    assert total == 2


def test_filters_swap_when_inverted():
    f = VisitFilters(date_from="2026-07-20", date_to="2026-07-10")
    assert f.date_from == "2026-07-10"
    assert f.date_to == "2026-07-20"


def test_gender_and_age_filters(repo):
    repo.insert_visit(_visit(gender="Hombre", age_range="26-35"))
    repo.insert_visit(_visit(gender="Mujer", age_range="18-25"))
    repo.insert_visit(_visit(gender="Desconocido", age_range="Desconocido"))

    f = VisitFilters(date_from="2026-07-15", date_to="2026-07-15", genders=["Mujer"])
    _, total = repo.query_visits(f)
    assert total == 1

    f = VisitFilters(date_from="2026-07-15", date_to="2026-07-15", include_unknown=False)
    _, total = repo.query_visits(f)
    assert total == 2  # excluye la fila Desconocido


def test_min_dwell_filter(repo):
    repo.insert_visit(_visit(dwell_seconds=10))
    repo.insert_visit(_visit(dwell_seconds=120))

    f = VisitFilters(date_from="2026-07-15", date_to="2026-07-15", min_dwell=60)
    _, total = repo.query_visits(f)
    assert total == 1


def test_summary_aggregates_correctly(repo):
    repo.insert_visit(_visit(gender="Hombre", person_uid="uid-1"))
    repo.insert_visit(_visit(gender="Hombre", person_uid="uid-1"))  # misma persona, 2 visitas
    repo.insert_visit(_visit(gender="Mujer", person_uid="uid-2"))
    repo.insert_visit(_visit(gender="Desconocido", age_range="Desconocido"))

    summary = repo.summary(VisitFilters(date_from="2026-07-15", date_to="2026-07-15"))
    assert summary["total_visits"] == 4
    assert summary["unique_persons"] == 2  # solo cuenta person_uid no nulos, distintos
    assert summary["total_men"] == 2
    assert summary["total_women"] == 1
    assert summary["classified_visits"] == 3
    assert summary["classified_pct"] == 75.0


def test_timeseries_day_granularity(repo):
    repo.insert_visit(_visit())
    repo.insert_visit(_visit(
        started_at=datetime.datetime(2026, 7, 16, 10, 0, tzinfo=datetime.timezone.utc),
        ended_at=datetime.datetime(2026, 7, 16, 10, 1, tzinfo=datetime.timezone.utc),
    ))

    points = repo.timeseries(
        VisitFilters(date_from="2026-07-15", date_to="2026-07-16"), granularity="day"
    )
    buckets = {p["bucket"]: p["total"] for p in points}
    assert buckets.get("2026-07-15") == 1
    assert buckets.get("2026-07-16") == 1


def test_breakdown_by_gender(repo):
    repo.insert_visit(_visit(gender="Hombre"))
    repo.insert_visit(_visit(gender="Hombre"))
    repo.insert_visit(_visit(gender="Mujer"))

    items = repo.breakdown(
        VisitFilters(date_from="2026-07-15", date_to="2026-07-15"), by="gender"
    )
    counts = {i["key"]: i["count"] for i in items}
    assert counts["Hombre"] == 2
    assert counts["Mujer"] == 1


def test_list_cameras_tracks_first_and_last_seen(repo):
    repo.insert_visit(_visit(camera_id="7"))
    repo.insert_visit(_visit(camera_id="7"))
    cameras = repo.list_cameras()
    assert len(cameras) == 1
    assert cameras[0]["camera_id"] == "7"
