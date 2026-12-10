import {createContext,useContext,useEffect,useState,type ReactNode} from 'react';
import {Speaker} from 'lucide-react';
import {api,type EquipmentType} from './api';
import {pageData,type Page} from './pagination';

type Media=Pick<EquipmentType,'id'|'name'|'image_url'>;
const ProductMedia=createContext<Record<string,Media>>({});
function ProductMediaProvider({children,path}:{children:ReactNode;path:string}){
 const [products,setProducts]=useState<Record<string,Media>>({});
 useEffect(()=>{
  let active=true,pending=false;const controller=new AbortController();
  async function refresh(){
   if(pending)return;pending=true;
   try{
    const first=pageData(await api<Page<Media>|Media[]>('equipment',`${path}?page=1&page_size=100`,{signal:controller.signal}));
    const rows=[...first.items];
    for(let page=2;page<=first.total_pages;page++)rows.push(...pageData(await api<Page<Media>|Media[]>('equipment',`${path}?page=${page}&page_size=100`,{signal:controller.signal})).items);
    if(active)setProducts(Object.fromEntries(rows.map(product=>[product.id,product])));
   }catch{/* Keep loaded images while an Equipment request is temporarily unavailable. */}
   finally{pending=false;}
  }
  const update=()=>{void refresh();};update();const timer=setInterval(update,30000);
  window.addEventListener('focus',update);window.addEventListener('echo-rent:products-changed',update);
  return()=>{active=false;controller.abort();clearInterval(timer);window.removeEventListener('focus',update);window.removeEventListener('echo-rent:products-changed',update);};
 },[path]);
 return <ProductMedia.Provider value={products}>{children}</ProductMedia.Provider>;
}
export function AdminProductMediaProvider({children}:{children:ReactNode}){return <ProductMediaProvider path="/admin/types">{children}</ProductMediaProvider>;}
export function CatalogProductMediaProvider({children}:{children:ReactNode}){return <ProductMediaProvider path="/catalog">{children}</ProductMediaProvider>;}
function Photo({src,name}:{src:string;name:string}){
 const [failed,setFailed]=useState(false);
 return <span className="product-thumbnail">{src&&!failed?<img src={src} alt={name} loading="lazy" onError={()=>setFailed(true)}/>:<Speaker size={24} aria-label={`Ảnh ${name}`}/>}</span>;
}
export function ProductIdentity({productId,name,imageUrl,children}:{productId?:string;name?:string;imageUrl?:string;children?:ReactNode}){
 const product=useContext(ProductMedia)[productId||''];const title=name||product?.name||'Sản phẩm';const src=imageUrl??product?.image_url??'';
 return <div className="product-identity"><Photo key={src} src={src} name={title}/><div className="product-identity-info"><strong>{title}</strong>{children}</div></div>;
}
