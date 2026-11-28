from math import ceil
from fastapi import HTTPException
from sqlalchemy import func, select


def paginate(session, query, page, page_size, serializer=None, batch=None):
    if page < 1 or page_size < 1 or page_size > 100:
        raise HTTPException(422, 'Trang phải từ 1 và số dòng mỗi trang trong khoảng 1–100.')
    total = session.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = session.execute(query.limit(page_size).offset((page-1)*page_size)).all()
    return dict(items=batch(rows) if batch else [serializer(row) for row in rows],page=page,page_size=page_size,total=total,total_pages=ceil(total/page_size))


def search_pattern(value):
    return '%' + value.strip().replace('\\','\\\\').replace('%','\\%').replace('_','\\_') + '%'


def sorted_query(query, columns, sort_by, sort_order, identity):
    if sort_by not in columns or sort_order not in ('asc','desc'):
        raise HTTPException(422, 'Cách sắp xếp không hợp lệ.')
    column = columns[sort_by]
    return query.order_by(None).order_by(column.asc() if sort_order=='asc' else column.desc(), identity.asc())
