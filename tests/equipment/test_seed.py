import json
from pathlib import Path
from sqlalchemy import select
from common.runtime import Session
from app.models import EquipmentCategory, EquipmentType, Unit
from app.seed import demo_id, seed


def test_seed_counts_metadata_and_replay_preserves_existing_data():
    definitions = json.loads(Path('/code/app/data/demo_catalogue.json').read_text())
    assert len(definitions) == 35 and sum(p['unit_count'] for p in definitions) == 96
    expected = {'SPEAKER': (6, 18), 'MICROPHONE': (5, 20), 'AMPLIFIER': (4, 8), 'MIXER': (4, 8),
                'PROCESSOR': (4, 8), 'PLAYER': (3, 6), 'RECORDING': (4, 8), 'ACCESSORY': (5, 20)}
    seed()
    ids = [demo_id(p['key']) for p in definitions]
    with Session.begin() as session:
        first = session.get(EquipmentType, ids[0])
        first.daily_rate = 123456  # Simulate an administrator editing seeded business data.
        row = session.scalar(select(Unit).where(Unit.type_id == ids[0]))
        row.condition = 'MAINTENANCE'
        unit_id = row.id
        before_ids = set(session.scalars(select(Unit.id).where(Unit.type_id.in_(ids))))
    seed()
    seed()
    with Session() as session:
        products = session.scalars(select(EquipmentType).where(EquipmentType.id.in_(ids))).all()
        assert len(products) == 35
        assert session.get(EquipmentType, ids[0]).daily_rate == 123456
        assert session.get(Unit, unit_id).condition == 'MAINTENANCE'
        assert set(session.scalars(select(Unit.id).where(Unit.type_id.in_(ids)))) == before_ids
        assert len(before_ids) == 96
        categories = {c.id: c.code for c in session.scalars(select(EquipmentCategory))}
        for code, (product_count, unit_count) in expected.items():
            subset = [p for p in products if categories[p.category_id] == code]
            assert len(subset) == product_count
            assert len(session.scalars(select(Unit).where(Unit.type_id.in_([p.id for p in subset]))).all()) == unit_count
        for p in products:
            assert p.brand and p.description and p.specifications and p.image_url.startswith('/demo/products/')
            assert p.daily_rate > 0 and p.damaged_rate > 0 and p.lost_rate > 0
