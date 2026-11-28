import {setToken,token} from './session';

export class HttpError extends Error{
 constructor(message:string,public status:number,public detail?:unknown){super(message);this.name='HttpError';}
}
export function rejectExpiredSession(status:number,sentToken:string|null){
 // A late response from an old request must never log out a freshly signed-in user.
 if(status!==401||!sentToken||token()!==sentToken)return;
 setToken(null);
 window.dispatchEvent(new CustomEvent('echo-rent:session-expired'));
}
