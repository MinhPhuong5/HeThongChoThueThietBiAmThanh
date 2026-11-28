import {setToken} from './session';
import {afterEach,expect,it,vi} from 'vitest';
import axios from 'axios';
import {currentUser,login,registerAccount} from './auth-api';

vi.mock('axios',()=>({default:{post:vi.fn(),get:vi.fn(),isAxiosError:(error:unknown)=>Boolean((error as {isAxiosError?:boolean})?.isAxiosError)}}));
afterEach(()=>{vi.resetAllMocks();sessionStorage.clear();setToken(null);});

it('registers through the same origin without a backend port',async()=>{
  const data={name:'Customer',email:'c@example.test',password:'long-test-password'};
  vi.mocked(axios.post).mockResolvedValue({data:{id:'customer'}});
  await registerAccount(data);
  expect(axios.post).toHaveBeenCalledWith('/api/auth/register',data);
});
it('restores identity through the same origin with the session token',async()=>{
  setToken('unit-test-token');
  vi.mocked(axios.get).mockResolvedValue({data:{id:'customer'}});
  expect(await currentUser()).toEqual({id:'customer'});
  expect(axios.get).toHaveBeenCalledWith('/api/auth/me',{headers:{Authorization:'Bearer unit-test-token'}});
});
it('keeps backend validation messages readable',async()=>{
  vi.mocked(axios.post).mockRejectedValue({isAxiosError:true,response:{data:{detail:[{msg:'Email không hợp lệ'}]}}});
  await expect(login({email:'invalid',password:'test'})).rejects.toThrow('Email không hợp lệ');
});
it('shows a retry message when the gateway cannot be reached',async()=>{
  vi.mocked(axios.post).mockRejectedValue({isAxiosError:true});
  await expect(login({email:'c@example.test',password:'test'})).rejects.toThrow('Không thể kết nối. Vui lòng thử lại.');
});
