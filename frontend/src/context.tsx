import {createContext,useContext,type Dispatch,type SetStateAction} from 'react';
import type {EquipmentType,User} from './api';
export type RentalWindow={start:string;end:string;deliveryAddress?:string};
export type CartItem = {type:EquipmentType;quantity:number};
export const AppContext=createContext<{authNotice?:string;setAuthNotice?:Dispatch<SetStateAction<string>>;rentalWindow?:RentalWindow;setRentalWindow?:Dispatch<SetStateAction<RentalWindow>>;user:User|null;setUser:Dispatch<SetStateAction<User|null>>;cart:CartItem[];setCart:Dispatch<SetStateAction<CartItem[]>>}>({user:null,setUser:()=>{},cart:[],setCart:()=>{}});
export const useApp=()=>useContext(AppContext);
