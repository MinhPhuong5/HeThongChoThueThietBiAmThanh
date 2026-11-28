def all_rows(client,path,**kwargs):
    """Explicitly traverse the public pagination contract for legacy scenario assertions."""
    params=dict(kwargs.pop('params',{}));rows=[];page=1
    while True:
        response=client.get(path,params={**params,'page':page,'page_size':100},**kwargs)
        response.raise_for_status();data=response.json()
        assert data['page']==page and data['page_size']==100
        rows.extend(data['items'])
        if page>=data['total_pages']:return rows
        page+=1
