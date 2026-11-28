import {afterEach,expect,it,vi} from 'vitest';
import {setToken,token} from './session';

afterEach(()=>{setToken(null);sessionStorage.clear();localStorage.clear();vi.restoreAllMocks();});

it('keeps authentication usable when browser storage writes are forbidden',()=>{
  vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw new Error('Persistence forbidden');});
  setToken('memory-test-token');
  expect(token()).toBe('memory-test-token');
  expect(sessionStorage.length).toBe(0);
  expect(localStorage.length).toBe(0);
  setToken(null);
  expect(token()).toBeNull();
});

it('restores authentication after reload and removes the persisted credential on logout',async()=>{
  sessionStorage.setItem('token','legacy-test-token');
  setToken('old-page-test-token');
  vi.resetModules();
  const newPage=await import('./session');
  expect(newPage.token()).toBe('old-page-test-token');
  newPage.setToken(null);
  expect(newPage.token()).toBeNull();
  expect(sessionStorage.getItem('token')).toBeNull();
});

it('allows the page to start when storage is inaccessible',()=>{
  vi.spyOn(Storage.prototype,'getItem').mockImplementation(()=>{throw new Error('Storage disabled');});
  expect(()=>token()).not.toThrow();
});
