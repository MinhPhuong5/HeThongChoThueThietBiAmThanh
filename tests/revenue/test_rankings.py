"""A product moving category must remain one product in the overall ranking."""
import uuid
from common.runtime import Session,settings
from app.main import Event,record,report,options
from app.models import Entry

def test_top_product_merges_category_and_name_history_without_rewriting_snapshots():
    assert settings.test_mode
    product=str(uuid.uuid4());first=str(uuid.uuid4());second=str(uuid.uuid4())
    with Session() as db:
        for category,name,quantity,amount in [(first,'Tên ban đầu',1,100),(second,'Tên sau đổi danh mục',2,200)]:
            body=dict(source_id=str(uuid.uuid4()),order_id=str(uuid.uuid4()),customer_id=str(uuid.uuid4()),stage='HANDOVER',occurred_at='2090-01-01T10:00:00+07:00',total=amount,lines=[dict(kind='RENTAL',product_id=product,product_name=name,category_id=category,category_name=category,daily_rate=100,quantity=quantity,amount=amount)])
            record(Event(**body),db)
        result=report(db,[Entry.product_id==product],'year')
        assert len(result['products'])==2  # Original category/name snapshots remain intact.
        assert len(result['top_quantity'])==1
        assert result['top_quantity'][0]['quantity']==3
        assert result['top_revenue'][0]['rental_revenue']==300 and result['top_revenue'][0]['rental']==300 and result['top_revenue'][0]['total']==300
        assert result['top_quantity'][0]['category_name']=='Nhiều danh mục'
        scoped=report(db,[Entry.product_id==product,Entry.category_id==second],'year')
        assert scoped['top_quantity'][0]['quantity']==2 and scoped['top_revenue'][0]['rental_revenue']==200
        choice=next(p for p in options(db)['products'] if p['id']==product)
        assert choice['category_ids']==sorted([first,second])
        assert len(choice['category_ids'])==2
