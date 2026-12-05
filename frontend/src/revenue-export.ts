type Filters={start:string;end:string;grain:string;category_id:string;product_id:string;kind:string;search:string};
type Options={categories:{id:string;name:string}[];products:{id:string;name:string}[]};
function filenamePart(value:string,limit=32){
 return value.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[đĐ]/g,'d').replace(/[^a-zA-Z0-9]+/g,'-').replace(/^-|-$/g,'').slice(0,limit).replace(/-$/,'');
}
export function revenueExportFilename(filters:Filters,options:Options,at=new Date()){
 const grains:Record<string,string>={day:'ngay',month:'thang',quarter:'quy',year:'nam'};
 const kinds:Record<string,string>={RENTAL:'Tien-thue',OVERDUE:'Qua-han',COMPENSATION:'Boi-thuong',SHIPPING:'Giao-hang'};
 const parts=['Echo-Rent','Doanh-thu',filters.start||'Tu-dau','den',filters.end||'Hien-tai','Theo-'+(grains[filters.grain]||'ngay')];
 if(filters.category_id)parts.push('DM-'+filenamePart(options.categories.find(c=>c.id===filters.category_id)?.name||filters.category_id,28));
 if(filters.product_id)parts.push('SP-'+filenamePart(options.products.find(p=>p.id===filters.product_id)?.name||filters.product_id,36));
 if(!filters.category_id&&!filters.product_id)parts.push('Tat-ca-san-pham');
 if(filters.kind)parts.push(kinds[filters.kind]||filenamePart(filters.kind,16));
 if(filters.search)parts.push('Ma-'+filenamePart(filters.search,24));
 const date=Object.fromEntries(new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Ho_Chi_Minh',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',fractionalSecondDigits:3,hourCycle:'h23'}).formatToParts(at).map(p=>[p.type,p.value]));
 parts.push(`Xuat-${date.year}${date.month}${date.day}-${date.hour}${date.minute}${date.second}-${date.fractionalSecond}`);
 return parts.join('_')+'.xlsx';
}
