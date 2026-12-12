import http from 'k6/http';
import {check,sleep} from 'k6';
import {Rate} from 'k6/metrics';
const base=__ENV.BASE_URL||'http://127.0.0.1:8000';
const bad=new Rate('business_failures');
const origin=base;
const headers={'Content-Type':'application/json','Origin':origin};
export const options={
  scenarios:{authenticated:{executor:'constant-vus',vus:20,duration:'30s'}},
  thresholds:{http_req_failed:['rate<0.01'],http_req_duration:['p(95)<300'],business_failures:['rate==0']},
  summaryTrendStats:['avg','med','p(95)','p(99)','max'],
};
function params(token,tag){
  return {headers:{...headers,Cookie:'xportready_session='+token},tags:{name:tag},jar:new http.CookieJar()};
}
function register(email){
  const r=http.post(base+'/api/auth/register',JSON.stringify({email,password:'synthetic-load-password'}),{headers,jar:new http.CookieJar(),tags:{name:'register'}});
  if(r.status!==201||!r.cookies.xportready_session)throw new Error('Synthetic registration failed');
  return r.cookies.xportready_session[0].value;
}
export function setup(){
  const nonce=Date.now();
  const owner=register('load-owner-'+nonce+'@example.test');
  const viewerEmail='load-viewer-'+nonce+'@example.test';
  const viewer=register(viewerEmail);
  const outsider=register('load-outsider-'+nonce+'@example.test');
  const o=http.post(base+'/api/organizations',JSON.stringify({name:'Synthetic load organization'}),params(owner,'create_org'));
  if(o.status!==201)throw new Error('Organization creation failed');
  const oid=o.json('id');
  const m=http.put(base+'/api/organizations/'+oid+'/members',JSON.stringify({email:viewerEmail,role:'viewer'}),params(owner,'add_viewer'));
  if(m.status!==200)throw new Error('Membership creation failed');
  const p=http.post(base+'/api/projects?organization_id='+oid,JSON.stringify({name:'Synthetic shared project',weight_kg:5}),params(owner,'create_project'));
  if(p.status!==201)throw new Error('Project creation failed');
  return {owner,viewer,outsider,pid:p.json('id')};
}
export default function(data){
  const path=base+'/api/projects/'+data.pid;
  const denied={...params(data.outsider,'outsider_report'),responseCallback:http.expectedStatuses(404)};
  const readOnly={...params(data.viewer,'viewer_write'),responseCallback:http.expectedStatuses(404)};
  const r=http.batch([
    ['GET',path+'/report',null,params(data.owner,'owner_report')],
    ['GET',path+'/report',null,params(data.viewer,'viewer_report')],
    ['GET',path+'/report',null,denied],
    ['PATCH',path+'/requirements/invoice',JSON.stringify({status:'documented'}),readOnly],
  ]);
  const results=[
    check(r[0],{'owner report 200':x=>x.status===200}),
    check(r[1],{'viewer report 200':x=>x.status===200}),
    check(r[2],{'outsider denied':x=>x.status===404}),
    check(r[3],{'viewer write denied':x=>x.status===404})
  ];
  bad.add(!results.every(Boolean));
  sleep(.4);
}
export function handleSummary(data){
  const m=data.metrics;
  const result={vus:20,duration:'30s',requests:m.http_reqs.values.count,requests_per_second:m.http_reqs.values.rate,p95_ms:m.http_req_duration.values['p(95)'],error_rate:m.http_req_failed.values.rate,business_failure_rate:m.business_failures.values.rate,thresholds:{http:m.http_req_duration.thresholds,errors:m.http_req_failed.thresholds,business:m.business_failures.thresholds}};
  return {'stdout':JSON.stringify(result,null,2)+'\n','benchmark-results/authenticated-summary.json':JSON.stringify(result,null,2)+'\n'};
}
