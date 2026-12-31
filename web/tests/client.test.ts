import { expect, test } from "bun:test";
import type { ExtensionApi } from "@hanafubuki/extension-sdk";
import { instanceClient, rpc, TYPE } from "../src/shared/client";

function fixture(type = TYPE, running = false, origin="http://127.0.0.1:12345") {
  const calls: unknown[]=[];
  const completed: unknown[]=[];
  const api={
    backend:{url:origin,async fetch(path:string, init:RequestInit){
      calls.push({path,init});
      return Response.json({result:{installed:"3.0",running:false}});
    }},
    meta:{host:{bridgeToken:"fixture-token"}},
    tauri:{async invoke(command:string,args:unknown){
      calls.push({command,args});
      if(command==="get_webui_instance")return {instance:{id:"fixture",configRevision:4},install:{type,instanceIdentity:"identity",spec:{pythonVersion:"3.12",version:"3.0"}},reinstallAction:{state:"available"}};
      if(command==="list_instance_launches")return running?[{instanceId:"fixture",phase:"running"}]:[];
      if(command==="start_instance_reinstall")return {operationId:"op",phase:"runningSteps"};
      if(command==="get_instance_install")return {operationId:"op",phase:"completed"};
    }},
  } as unknown as ExtensionApi;
  const client=instanceClient(api,"fixture",value=>completed.push(value));
  return {api,client,calls,completed};
}
test("native updates use identity revision and unchanged install options",async()=>{
  const {client,calls,completed}=fixture();
  await client.updateInstance({version:"3.1"},"update",{confirm:false});
  expect(calls.at(-1)).toEqual({command:"start_instance_reinstall",args:{request:{
    instanceId:"fixture",expectedInstanceIdentity:"identity",expectedConfigRevision:4,mode:"update",
    recreateComponents:[],spec:{pythonVersion:"3.12",version:"3.1"},
  }}});
  await client.poll();
  expect(completed).toEqual([undefined]);
});
test("reject other instance type and active launches",async()=>{
  for(const {client,calls} of [fixture("builtin:comfyui"),fixture(TYPE,true)]){
    await expect(client.updateInstance({version:"3.1"},"update",{confirm:false})).rejects.toThrow();
    expect(calls.some(c=>JSON.stringify(c).includes("start_instance_reinstall"))).toBe(false);
  }
});
test("RPC authenticates only to exact supervised loopback",async()=>{
  const {api,calls}=fixture();
  await rpc(api,"status",{instanceId:"fixture"});
  expect(calls[0]).toMatchObject({path:"/rpc",init:{headers:{Authorization:"Bearer fixture-token"},redirect:"error",cache:"no-store"}});
  for(const origin of ["https://127.0.0.1:12345","http://localhost:12345","http://127.0.0.1:12345/path","http://127.0.0.1:12345@evil.example"]){
    const bad=fixture(TYPE,false,origin);
    await expect(rpc(bad.api,"status",{})).rejects.toThrow();
    expect(bad.calls).toHaveLength(0);
  }
});
