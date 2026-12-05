import {useEffect,useState} from 'react';
import type {CartItem,RentalWindow} from './context';

const emptyWindow=()=>({start:'',end:''});
const draftKey=(userId:string)=>`echo-rent:draft:${userId}`;

function readDraft(userId:string){
 try{
  const data=JSON.parse(localStorage.getItem(draftKey(userId))||'null');
  const cart:CartItem[]=Array.isArray(data?.cart)?data.cart.filter((item:CartItem)=>item?.type&&typeof item.type.id==='string'&&typeof item.type.name==='string'&&Number.isInteger(item.quantity)&&item.quantity>0&&item.quantity<=100):[];
  const rentalWindow:RentalWindow=typeof data?.rentalWindow?.start==='string'&&typeof data?.rentalWindow?.end==='string'?{start:data.rentalWindow.start,end:data.rentalWindow.end,...(typeof data.rentalWindow.deliveryAddress==='string'?{deliveryAddress:data.rentalWindow.deliveryAddress.slice(0,500)}:{})}:emptyWindow();
  return {cart,rentalWindow};
 }catch{return {cart:[],rentalWindow:emptyWindow()};}
}

export function useWorkspaceState(userId:string|undefined){
 const [cart,setCart]=useState<CartItem[]>([]),[rentalWindow,setRentalWindow]=useState<RentalWindow>(emptyWindow),[loadedFor,setLoadedFor]=useState<string|null>(null);
 useEffect(()=>{
  const draft=userId?readDraft(userId):{cart:[],rentalWindow:emptyWindow()};
  setCart(draft.cart);setRentalWindow(draft.rentalWindow);setLoadedFor(userId||null);
 },[userId]);
 useEffect(()=>{
  if(!userId||loadedFor!==userId)return;
  try{localStorage.setItem(draftKey(userId),JSON.stringify({cart,rentalWindow}));}catch{/* Work in memory if storage is unavailable. */}
 },[userId,loadedFor,cart,rentalWindow]);
 return {cart,setCart,rentalWindow,setRentalWindow,ready:!userId||loadedFor===userId};
}

export function safeReturnPath(value:unknown){
 if(typeof value!=='string'||!value.startsWith('/')||value.startsWith('//')||value.includes('\\'))return null;
 const path=value.split(/[?#]/)[0];
 return ['/login','/register','/payment-return'].includes(path)?null:value;
}
export function lastRoute(userId:string){
 try{return safeReturnPath(sessionStorage.getItem(`echo-rent:route:${userId}`));}catch{return null;}
}
export function rememberRoute(userId:string,path:string){
 if(safeReturnPath(path))try{sessionStorage.setItem(`echo-rent:route:${userId}`,path);}catch{/* Navigation still works without storage. */}
}

export function readCatalogFilter(userId:string|undefined){
 try{const data=JSON.parse(localStorage.getItem(`echo-rent:catalog:${userId||'guest'}`)||'null');return {search:typeof data?.search==='string'?data.search:'',category:typeof data?.category==='string'?data.category:''};}
 catch{return {search:'',category:''};}
}
export function saveCatalogFilter(userId:string|undefined,search:string,category:string){
 try{localStorage.setItem(`echo-rent:catalog:${userId||'guest'}`,JSON.stringify({search,category}));}catch{/* Filters work without storage. */}
}
