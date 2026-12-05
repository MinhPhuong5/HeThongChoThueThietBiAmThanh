// HTTP fixtures for existing cart component tests; never imported by application code.
export function quoteFixture(options?:RequestInit,available=4){
 const body=JSON.parse(String(options?.body||'{}'));
 const valid=Boolean(body.start_at&&body.end_at&&available>0);
 return {items:(body.items||[]).map((item:{type_id:string;quantity:number})=>({...item,max_quantity:available,stock_count:available,rentable:available>=item.quantity,issue:available>=item.quantity?null:'Không đủ thiết bị.'})),valid,quote_token:valid?'test-quote':null,daily_total:120000,rental_total:120000,shipping_fee:30000,total:150000,rental_days:1};
}
