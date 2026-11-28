// Persist only the authentication credential for this browser tab.
// Business data remains in the backend; never put it in browser storage.
let accessToken:string|null=null;
export function token(){
  try{return sessionStorage.getItem('token')??accessToken;}
  catch{return accessToken;}
}
export function setToken(value:string|null){
  accessToken=value;
  try{
    if(value)sessionStorage.setItem('token',value);
    else sessionStorage.removeItem('token');
  }catch{/* Keep authentication usable in memory when storage is disabled. */}
}
