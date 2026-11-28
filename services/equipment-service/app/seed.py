"""Idempotent demonstration data in the Equipment Service's own database only."""
import json
import uuid
from pathlib import Path
from sqlalchemy import select, text
from common.runtime import Session
from app.models import EquipmentCategory, EquipmentType, Unit

NAMESPACE = uuid.UUID('edc78453-ae7a-4adb-8e59-f1a9ab27b1b4')


def demo_id(key):
    return str(uuid.uuid5(NAMESPACE, key))


def seed():
    definitions = json.loads((Path(__file__).parent / 'data/demo_catalogue.json').read_text(encoding='utf-8'))
    defaults = json.loads((Path(__file__).parents[1] / 'alembic/data/0004_categories.json').read_text(encoding='utf-8'))
    created_types = created_units = 0
    skipped = []
    with Session.begin() as session:
        session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended('echo-rent-demo-seed',0))"))
        for definition in defaults:
            if not session.scalar(select(EquipmentCategory.id).where(EquipmentCategory.code == definition['code'])):
                session.add(EquipmentCategory(code=definition['code'], name=definition['name'], description=definition['description']))
        session.flush()
        categories = {c.code: c.id for c in session.scalars(select(EquipmentCategory))}
        for definition in definitions:
            type_id = demo_id(definition['key'])
            existing = session.get(EquipmentType, type_id)
            if existing is None:
                if session.scalar(select(EquipmentType.id).where(EquipmentType.name == definition['name'])):
                    skipped.append(definition['key'])
                    continue
                values = {key: definition[key] for key in ('name', 'brand', 'description', 'specifications', 'image_url', 'daily_rate', 'damaged_rate', 'lost_rate')}
                session.add(EquipmentType(id=type_id, category_id=categories[definition['category_code']], **values))
                session.flush()
                created_types += 1
            for index in range(1, definition['unit_count'] + 1):
                unit_id = demo_id(f"{definition['key']}:unit:{index}")
                if session.get(Unit, unit_id):
                    continue
                code = f"{definition['unit_prefix']}-{index:08d}"
                if session.scalar(select(Unit.id).where(Unit.code == code)):
                    skipped.append(code)
                    continue
                session.add(Unit(id=unit_id, type_id=type_id, code=code))
                created_units += 1
    print(json.dumps(dict(created_products=created_types, created_units=created_units, conflicts_skipped=skipped)))


if __name__ == '__main__':
    seed()
