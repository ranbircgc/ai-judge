import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from './App';
const KEY='test-only-ui-key';
const local=[{name:'local:8b',size:4000000000,details:{family:'Ollama'}},{name:'local:1b',size:1000000000,details:{family:'Ollama'}}];
const cloud=[{name:'cloud:groq:mock-a',display_name:'Cloud Candidate',source:'cloud',size:0,details:{family:'Groq'}},{name:'cloud:groq:mock-j',display_name:'Cloud Judge',source:'cloud',size:0,details:{family:'Groq'}}];
const json=(value:unknown,status=200)=>new Response(JSON.stringify(value),{status,headers:{'Content-Type':'application/json'}});
type RequestRecord={path:string;body:any;headers:Headers};
let records:RequestRecord[]=[];
function mockApi(localOnline:boolean, badKey=false, saved:unknown[]=[], rejectRun=false){
 vi.stubGlobal('fetch',vi.fn(async (url:RequestInfo|URL,init?:RequestInit)=>{
   const path=String(url).replace('/api/v1','');const body=init?.body?JSON.parse(String(init.body)):null;const headers=new Headers(init?.headers);
   records.push({path,body,headers});
   if(path==='/health')return json({status:localOnline?'ok':'degraded',ollama:localOnline?'connected':'unavailable'});
   if(path==='/models')return localOnline?json(local):json({detail:'Ollama offline'},503);
   if(path==='/settings')return json({temperature:.2,max_tokens:1200});
   if(path==='/benchmarks/catalog')return json([]);
   if(path==='/evaluations'&&!body)return json(saved);
   if(path==='/cloud/models')return badKey?json({detail:'Provider: API key rejected'},400):json(cloud);
   if(path==='/evaluations'&&body&&rejectRun)return json({detail:'Provider quota unavailable'},429);
   if(path==='/evaluations'&&body)return json({id:'UI-MOCK',question:body.question,category:'auto',mode:body.mode,generator_models:body.generator_models,judge_model:body.judge_model,status:'complete',stage:'Final verdict',confidence:'MEDIUM',final_answer:'56',rationale:'Mock response',created_at:'2026-12-27T00:00:00Z',responses:[],audit:null},202);
   return json({detail:'Unexpected test request'},404);
 }));
}
beforeEach(()=>{records=[];localStorage.clear();vi.stubGlobal('scrollTo',vi.fn());});
afterEach(()=>{cleanup();vi.unstubAllGlobals();vi.restoreAllMocks()});
async function connect(u:ReturnType<typeof userEvent.setup>){
 const toggle=screen.queryByRole('button',{name:/Show cloud connection/});if(toggle)await u.click(toggle);
 await u.type(screen.getByLabelText('Cloud API key'),KEY);
 await u.click(screen.getByRole('button',{name:'Connect & list models'}));
 await screen.findByRole('checkbox',{name:/Cloud Candidate/});
}
describe('optional cloud UI',()=>{
 it('runs cloud-only with Ollama down, explicit consent, and session-only key',async()=>{
   mockApi(false);const u=userEvent.setup();render(<App/>);
   await screen.findByText('Ollama offline');await connect(u);
   await u.click(screen.getByRole('checkbox',{name:/Cloud Candidate/}));
   await u.selectOptions(screen.getByLabelText('Judge model'),'cloud:groq:mock-j');
   await u.type(screen.getByLabelText('Evaluation question'),'What is seven times eight?');
   const button=screen.getByRole('button',{name:'Run evaluation'});
   expect((button as HTMLButtonElement).disabled).toBe(true);
   await u.click(screen.getByRole('checkbox',{name:/I agree to send my question/}));
   expect((button as HTMLButtonElement).disabled).toBe(false);
   await u.click(button);await screen.findByText('Evaluation workspace');
   const call=records.find(r=>r.path==='/evaluations'&&r.body)!;
   expect(call.body.mode).toBe('cloud');expect(call.body.cloud_consent).toBe(true);expect(call.body.cloud_provider).toBe('groq');
   expect(call.headers.get('X-AI-Judge-Key')).toBe(KEY);expect(JSON.stringify(call.body)).not.toContain(KEY);
   expect(JSON.stringify(localStorage)).not.toContain(KEY);
 });
 it('keeps local evaluation offline even when cloud catalog is connected',async()=>{
   mockApi(true);const u=userEvent.setup();render(<App/>);
   await screen.findByText('Ollama connected');await connect(u);
   await u.type(screen.getByLabelText('Evaluation question'),'Local question');
   expect(screen.queryByRole('checkbox',{name:/I agree to send my question/})).toBeNull();
   await u.click(screen.getByRole('button',{name:'Run evaluation'}));
   await screen.findByText('Evaluation workspace');
   const call=records.find(r=>r.path==='/evaluations'&&r.body)!;
   expect(call.body.mode).toBe('offline');expect(call.body.cloud_provider).toBeUndefined();
   expect(call.headers.get('X-AI-Judge-Key')).toBeNull();
 });
 it('requires consent for hybrid mode and submits the selected provider only',async()=>{
   mockApi(true);const u=userEvent.setup();render(<App/>);
   await screen.findByText('Ollama connected');await connect(u);
   await u.click(screen.getByRole('checkbox',{name:/Cloud Candidate/}));
   await u.type(screen.getByLabelText('Evaluation question'),'Compare two models');
   const button=screen.getByRole('button',{name:'Run evaluation'});
   expect((button as HTMLButtonElement).disabled).toBe(true);
   await u.click(screen.getByRole('checkbox',{name:/I agree to send my question/}));
   await u.click(button);await screen.findByText('Evaluation workspace');
   const call=records.find(r=>r.path==='/evaluations'&&r.body)!;
   expect(call.body.mode).toBe('hybrid');expect(call.body.generator_models).toContain('local:1b');expect(call.headers.get('X-AI-Judge-Key')).toBe(KEY);
 });
 it('disconnect removes the API key and cloud selection',async()=>{
   mockApi(false);const u=userEvent.setup();render(<App/>);
   await screen.findByText('Ollama offline');await connect(u);
   await u.click(screen.getByRole('checkbox',{name:/Cloud Candidate/}));
   await u.selectOptions(screen.getByLabelText('Judge model'),'cloud:groq:mock-j');
   await u.click(screen.getByRole('button',{name:'Disconnect'}));
   await waitFor(()=>expect((screen.getByLabelText('Cloud API key') as HTMLInputElement).value).toBe(''));
   expect(screen.queryByRole('checkbox',{name:/Cloud Candidate/})).toBeNull();
   expect((screen.getByRole('button',{name:'Run evaluation'}) as HTMLButtonElement).disabled).toBe(true);
 });
 it('handles provider authentication failure without exposing test key',async()=>{
   mockApi(false,true);const u=userEvent.setup();render(<App/>);
   await screen.findByText('Ollama offline');
   await u.type(screen.getByLabelText('Cloud API key'),KEY);
   await u.click(screen.getByRole('button',{name:'Connect & list models'}));
   await screen.findByText('Provider: API key rejected');
   expect(screen.queryByRole('checkbox',{name:/Cloud Candidate/})).toBeNull();
   expect(screen.queryByRole('checkbox',{name:/I agree to send my question/})).toBeNull();
 });
});

it('shows planned model calls and distinct exact-answer winner diagnostics',async()=>{
 const saved={id:'UI-V4',methodology_version:4,question:'Known answer probe',category:'Benchmark',mode:'offline',generator_models:['local:1b','local:8b'],judge_model:'local:8b',status:'complete',stage:'Final verdict',confidence:'MEDIUM',best_model:'local:1b',final_answer:'56',rationale:'Exact check',created_at:'2026-12-27T00:00:00Z',responses:[],audit:{config:{profile:'fast',seed:42,temperature:0,context_tokens:8192,max_tokens:256,reference:''},events:[],comparisons:[],objective:{expected:'56',kind:'numeric',generators:{},final:{status:'pass',reason:'Exact match'}},review:null,telemetry:{calls:[],adjudication:{winner:'local:1b',basis:'exact_benchmark',rubric_winner:'local:8b',pairwise_winner:null,score_margin:22,abstention_margin:3,judge_preference_check:'fail',exact_winner:'local:1b',flags:['Judge preferred a response that failed the exact benchmark.']},usage:{calls:3,valid_calls:2,reported_input_tokens:24,reported_output_tokens:8,input_missing:1,output_missing:1,wall_ms:12}}}};
 mockApi(true,false,[saved]);const u=userEvent.setup();render(<App/>);
 await screen.findByText('Ollama connected');await screen.findByText('Planned model calls');
 await u.click(screen.getByRole('button',{name:/Known answer probe/}));
 await screen.findByText('Exact-answer winner: local:1b');
 await screen.findByText('Decision diagnostics');await screen.findByText('Judge preferred a response that failed the exact benchmark.');
 await screen.findByText('Input tokens reported');
});

it('requires fresh cloud consent when the prompt changes or the user changes workspace',async()=>{
 mockApi(false,false,[],true);const u=userEvent.setup();render(<App/>);
 await screen.findByText('Ollama offline');await connect(u);
 await u.click(screen.getByRole('checkbox',{name:/Cloud Candidate/}));
 await u.selectOptions(screen.getByLabelText('Judge model'),'cloud:groq:mock-j');
 const question=screen.getByLabelText('Evaluation question');
 await u.type(question,'Compare two approaches');
 const consent=()=>screen.getByRole('checkbox',{name:/I agree to send my question/}) as HTMLInputElement;
 const run=()=>screen.getByRole('button',{name:'Run evaluation'}) as HTMLButtonElement;
 await u.click(consent());expect(run().disabled).toBe(false);
 await u.type(question,' with a new detail');
 expect(consent().checked).toBe(false);expect(run().disabled).toBe(true);
 await u.click(consent());expect(run().disabled).toBe(false);
 await u.click(screen.getByRole('button',{name:'Benchmarks'}));
 await u.click(screen.getByRole('button',{name:'Courtroom'}));
 expect(consent().checked).toBe(false);expect(run().disabled).toBe(true);
 expect(records.filter(r=>r.path==='/evaluations'&&r.body)).toHaveLength(0);
 await u.click(consent());await u.click(run());
 await screen.findByText('Provider quota unavailable');
 expect(consent().checked).toBe(false);expect(run().disabled).toBe(true);
 expect(records.filter(r=>r.path==='/evaluations'&&r.body)).toHaveLength(1);
});
