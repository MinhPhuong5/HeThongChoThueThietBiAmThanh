import {useState, type ReactNode} from 'react';
import {AlertCircle, Package, X} from 'lucide-react';
import {statusLabels} from './api';

export function Badge({status}:{status:string}){return <span className={`badge status-${status}`}>{statusLabels[status]||status}</span>;}
export function Empty({children}:{children:ReactNode}){return <div className="empty"><Package size={36}/><h3>{children}</h3></div>;}
export function ErrorBox({message}:{message:string}){return message?<div role="alert" className="error"><AlertCircle size={18}/>{message}</div>:null;}
export function WarningBox({message}:{message:string}){return <div role="status" className="warning"><AlertCircle size={18}/>{message}</div>;}
export function Modal({title,children,onClose,hideClose=false}:{title:string;children:ReactNode;onClose:()=>void;hideClose?:boolean}){return <div className="overlay" onClick={onClose}><section className="modal" role="dialog" aria-modal="true" aria-label={title} onClick={e=>e.stopPropagation()}><div className="modal-title"><h2>{title}</h2>{!hideClose&&<button className="icon-button" aria-label="Đóng" onClick={onClose}><X/></button>}</div>{children}</section></div>;}
export function Action({children,onClick,className='',disabled=false}:{children:ReactNode;onClick:()=>Promise<void>;className?:string;disabled?:boolean}){const [busy,setBusy]=useState(false);const [error,setError]=useState('');return <div className="action"><button className={className} disabled={busy||disabled} onClick={async()=>{setBusy(true);setError('');try{await onClick();}catch(e){setError((e as Error).message);}finally{setBusy(false);}}}>{busy?'Đang xử lý…':children}</button><ErrorBox message={error}/></div>;}
