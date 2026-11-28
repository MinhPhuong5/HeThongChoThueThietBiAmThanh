import axios from 'axios';
import {token,type User} from './api';

export class AuthError extends Error{
  constructor(message:string,public status?:number){super(message);this.name='AuthError';}
}

async function authRequest<T>(request:()=>Promise<{data:T}>):Promise<T>{
  try{return (await request()).data;}
  catch(error){
    if(axios.isAxiosError(error)){
      const detail=error.response?.data?.detail;
      const message=typeof detail==='string'?detail:Array.isArray(detail)?detail.map((item:{msg:string})=>item.msg).join('; '):error.response?.status===403?'Bạn không có quyền truy cập chức năng này.':'Không thể kết nối. Vui lòng thử lại.';
      throw new AuthError(message,error.response?.status);
    }
    throw error;
  }
}

export const login=(data:{email:string;password:string})=>authRequest<{access_token:string;user:User}>(()=>axios.post('/api/auth/login',data));
export const registerAccount=(data:{name:string;email:string;password:string})=>authRequest<User>(()=>axios.post('/api/auth/register',data));
export const currentUser=()=>authRequest<User>(()=>axios.get('/api/auth/me',{headers:{Authorization:`Bearer ${token()}`}}));
