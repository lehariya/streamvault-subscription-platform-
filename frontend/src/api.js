const BASE=import.meta.env.VITE_API_URL || "http://127.0.0.1:5000/api";
export function token(){return localStorage.getItem("sv_token")}
export async function api(path, options={}){
  const headers={"Content-Type":"application/json",...(options.headers||{})};
  if(token()) headers.Authorization=`Bearer ${token()}`;
  const response=await fetch(`${BASE}${path}`,{...options,headers});
  const data=await response.json().catch(()=>({error:"Unexpected server response"}));
  if(!response.ok) throw new Error(data.error||"Request failed");
  return data;
}
export function setToken(value){localStorage.setItem("sv_token",value)}
