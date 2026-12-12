import http from 'k6/http';
import {check,sleep} from 'k6';
import {Rate,Trend} from 'k6/metrics';
const base=__ENV.BASE_URL||'http://127.0.0.1:8000';
const bad=new Rate('business_failures');
const reportLatency=new Trend('report_latency',true);
const sourceLatency=new Trend('source_latency',true);
const advisorLatency=new Trend('advisor_latency',true);
export const options={
  scenarios:{read_flow:{executor:'constant-vus',vus:Number(__ENV.VUS||10),duration:__ENV.DURATION||'30s'}},
  thresholds:{http_req_failed:['rate<0.01'],http_req_duration:['p(95)<300'],business_failures:['rate<0.01']},
  summaryTrendStats:['avg','med','p(95)','p(99)','max'],
};
const headers={'Content-Type':'application/json'};
export function setup(){
  const h=http.get(base+'/api/health');
  if(h.status!==200)throw new Error('API not healthy');
  const r=http.post(base+'/api/projects',JSON.stringify({name:'Synthetic load test',weight_kg:5}),{headers});
  if(r.status!==201)throw new Error('Run only on a disposable unauthenticated test instance');
  return {id:r.json('id')};
}
export default function(data){
  const result=http.batch([
    ['GET',base+'/api/projects/'+data.id+'/report',null,{tags:{name:'report'}}],
    ['GET',base+'/api/sources',null,{tags:{name:'sources'}}],
  ]);
  const a=http.post(base+'/api/projects/'+data.id+'/advisor',JSON.stringify({question:'Apa dokumen pelengkap PEB?'}),{headers,tags:{name:'advisor'}});
  reportLatency.add(result[0].timings.duration);sourceLatency.add(result[1].timings.duration);advisorLatency.add(a.timings.duration);
  const ok=check(result[0],{'report 200':r=>r.status===200,'report contains project':r=>r.status===200&&!!r.json('project')})&&check(result[1],{'sources 200':r=>r.status===200})&&check(a,{'advisor 200':r=>r.status===200,'offline evidence':r=>r.status===200&&r.json('mode')==='extractive'&&r.json('sources').length>0});
  bad.add(!ok);
  sleep(.2);
}
export function handleSummary(data){
  const m=data.metrics;
  const compact={api_workers:Number(__ENV.API_WORKERS||1),vus:Number(__ENV.VUS||10),duration:__ENV.DURATION||'30s',requests:m.http_reqs.values.count,requests_per_second:m.http_reqs.values.rate,p95_ms:m.http_req_duration.values['p(95)'],endpoint_p95_ms:{report:m.report_latency.values['p(95)'],sources:m.source_latency.values['p(95)'],advisor:m.advisor_latency.values['p(95)']},error_rate:m.http_req_failed.values.rate,business_failure_rate:m.business_failures.values.rate,thresholds:{http:m.http_req_duration.thresholds,errors:m.http_req_failed.thresholds,business:m.business_failures.thresholds}};
  return {'stdout':JSON.stringify(compact,null,2)+'\n','benchmark-results/k6-summary.json':JSON.stringify(compact,null,2)+'\n'};
}
