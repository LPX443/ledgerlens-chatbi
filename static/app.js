"use strict";
const $ = id => document.getElementById(id);
const symbols = {
 database:"M3 6C3 1 21 1 21 6S3 11 3 6V18C3 23 21 23 21 18V6M3 12C3 17 21 17 21 12",
 history:"M3 11A9 9 0 1 1 5 18M3 5V11H9M12 7V12L16 14",
 book:"M12 6Q8 3 2 5V19Q8 17 12 20Q16 17 22 19V5Q16 3 12 6V20",
 calendar:"M7 3V7M17 3V7M4 10H20M6 5H18Q21 5 21 8V18Q21 21 18 21H6Q3 21 3 18V8Q3 5 6 5",
 sliders:"M3 7H8M12 7H21M3 17H13M17 17H21M8 7A2 2 0 1 0 12 7A2 2 0 1 0 8 7M13 17A2 2 0 1 0 17 17A2 2 0 1 0 13 17",
 download:"M12 3V15M7 10L12 15L17 10M4 15V20H20V15",
 star:"M10 4Q11 12 19 13Q11 14 10 22Q9 14 1 13Q9 12 10 4ZM19 2V8M16 5H22",
 arrow:"M4 12H20M14 6L20 12L14 18",right:"M9 6L15 12L9 18",
 rotate:"M4 10A8 8 0 0 1 18 6L20 9M20 4V9H15M20 14A8 8 0 0 1 6 18L4 15M4 20V15H9",
 close:"M6 6L18 18M18 6L6 18",sales:"M3 19H21M4 14L10 8L14 12L21 5M15 5H21V11",
 profit:"M4 20V12H8V20M11 20V4H15V20M18 20V9H22V20M2 20H23",
 orders:"M5 3H19V21L15 19L12 21L9 19L5 21ZM9 8H15M9 13H15",
 aov:"M3 7H21V20H3ZM8 7V6A4 4 0 0 1 16 6V7M8 11Q12 17 16 11",
 refund:"M4 10H14A5 5 0 1 1 14 20H9M4 10L10 4M4 10L10 16"
};
function icon(key){
 const svg = document.createElementNS("http://www.w3.org/2000/svg","svg");
 svg.setAttribute("viewBox","0 0 24 24");
 svg.setAttribute("aria-hidden","true");
 const path = document.createElementNS(svg.namespaceURI,"path");
 for(const [name,value] of Object.entries({d:symbols[key],stroke:"currentColor",fill:"none","stroke-width":1.8,"stroke-linecap":"round","stroke-linejoin":"round"})){
   path.setAttribute(name,value);
 }
 svg.append(path);
 return svg;
}
for(const n of document.querySelectorAll("[data-icon]")) {
 if(n.tagName==="BUTTON" && !n.getAttribute("aria-label")) n.setAttribute("aria-label",n.textContent);
 n.prepend(icon(n.dataset.icon));
}
function el(tag,text,cls) {
 const n=document.createElement(tag);
 if(text!==undefined) n.textContent=text;
 if(cls) n.className=cls;
 return n;
}
function button(text,action,cls) {
 const b=el("button",text,cls);
 b.type="button";
 b.onclick=action;
 return b;
}
function options(select,values,value) {
 select.replaceChildren(...Object.entries(values).map(([id,title])=>new Option(title,id)));
 select.value=value;
}
const modal=document.querySelector("dialog");
const content=$("modalContent");
function openDialog(title){
 content.replaceChildren();
 $("dialogTitle").textContent=title;
 modal.showModal();
}
$("close").onclick=()=>modal.close();
modal.onclick=e=>{if(e.target===modal && e.offsetX<0) modal.close()};
let meta,result,chart,busy=false,cumulative=false,page=0;
let past=[];
const dimensions=["city","category","channel","product"];
const money=new Intl.NumberFormat("zh-CN",{minimumFractionDigits:2,maximumFractionDigits:2});
function amount(v,metric,signed=false){
 if(v==null)return "—";
 const sign=v<0?"−":(v>0 && signed?"+":"");
 return sign+(metric==="orders"?Math.abs(v).toLocaleString("zh-CN"):money.format(Math.abs(v)/100));
}
function pct(v) {
 if(v==null)return "—";
 return (v>0?"+":"")+(100*v).toFixed(1)+"%";
}
function direction(v){return v<0?"down":v>0?"up":""}
function reportError(e,query=false){
 if(query){$("result").hidden=true;$("scope").hidden=true;$("export").hidden=true}
 $("error").hidden=false;
 $("error").textContent=e.message+(query&&result?" 本次未执行。可继续追问上次成功的查询，或从查询记录恢复。":"");
}
async function request(path,body,download=false){
 if(window.ledgerDemo) return window.ledgerDemo(path,body);
 const opts=body?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}:{};
 const r=await fetch("/api/"+path,opts);
 if(!r.ok){
  const issue=await r.json().catch(()=>({}));
  throw new Error(typeof issue.detail==="string"?issue.detail:"查询未完成，请核对筛选条件并重试。");
 }
 return download?r.blob():r.json();
}
function locked(value){
 busy=value;
 $("result").inert=value;
 $("submitText").textContent=value?"分析中":"分析";
 for(const n of document.querySelectorAll("button,select")) n.disabled=value;
}
async function load(path,body,label,remember=true){
 if(busy)return;
 locked(true);
 $("error").hidden=true;
 try{
  const next=await request(path,body);
  next.label=label;
  result=next;
  if(remember) past=[next,...past].slice(0,24);
  $("input").value="";
  render();
 }catch(e){
  if(result){
   $("group").value=result.plan.group;
   $("sort").value=result.plan.sort;
  }
  reportError(e,true);
 }finally{locked(false)}
}
function change(mods,label){
 return load("plan",{...result.plan,...mods},label);
}
function ask(question,fresh=false){
 const previous=fresh||!result?null:result.plan;
 return load("query",{question,previous,use_model:$("mode").value==="model"},question);
}
$("question").onsubmit=event=>{
 event.preventDefault();
 const text=$("input").value.trim();
 if(text) ask(text);
 else $("input").focus();
};
const suggestions=[
 ["只看福州","按渠道看订单量","哪个品类毛利最高？","按城市看净销售额"],
 ["上个月呢？","改看客单价","退款额最高的三款商品","按渠道看销售额"],
 ["11 月降额最大的三款商品","10 月各渠道的订单量","厦门 11 月哪个品类毛利最高？"]
];
function showSuggestions(){
 $("promptLabel").textContent=page===2?"新问题":"继续问";
 $("examples").replaceChildren(...suggestions[page].map(q=>button(q,()=>ask(q,page===2))));
}
$("more").onclick=()=>{page=(page+1)%suggestions.length;showSuggestions()};
$("group").onchange=e=>change({group:e.target.value,limit:0},"按"+meta.groups[e.target.value]+"分组");
$("sort").onchange=e=>change({sort:e.target.value,limit:0},meta.sorts[e.target.value]);
$("export").onclick=async()=>{
 const plan=result.plan;
 $("export").disabled=true;
 try{
  const file=await request("export",plan,true);
  const link=el("a");
  link.href=URL.createObjectURL(file);
  link.download="经营分析_2026年"+plan.month+"月_"+meta.metrics[plan.metric]+".xlsx";
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),20000);
 }catch(e){reportError(e)}finally{$("export").disabled=busy}
};
function filterDialog(){
 openDialog("调整分析条件");
 const p=result.plan;
 const inputs={};
 const fields={month:"月份",metric:"指标",...meta.groups,group:"分组",sort:"排序",limit:"排名数量"};
 const months=Object.fromEntries(meta.months.map(m=>[m,"2026 年 "+m+" 月"]));
 const choices={month:months,metric:meta.metrics,group:meta.groups,sort:meta.sorts,
   limit:{0:"全部",...Object.fromEntries(Array.from({length:10},(_,i)=>[i+1,"前 "+(i+1)+" 名"]))}};
 for(const k of dimensions)choices[k]={"":"全部"+fields[k],...Object.fromEntries(meta.lists[k].map(v=>[v,v]))};
 for(const [key,name] of Object.entries(fields)){
  const label=el("label",name);
  const select=el("select");
  options(select,choices[key],p[key]);
  inputs[key]=select;
  label.append(select);
  content.append(label);
 }
 const actions=el("div",undefined,"actions");
 actions.append(button("重置",()=>{for(const k in inputs)inputs[k].value=meta.base[k]}),
 button("应用",()=>{
  const plan=Object.fromEntries(Object.entries(inputs).map(([k,n])=>[k,n.value]));
  plan.month=Number(plan.month);
  plan.limit=Number(plan.limit);
  modal.close();
  change(plan,"自定义筛选");
 },"primary"));
 content.append(actions);
}
$("filters").onclick=filterDialog;
$("period").onclick=filterDialog;
$("guide").onclick=()=>{
 openDialog("指标口径");
 for(const [key,desc] of Object.entries(meta.definitions)){
  content.append(el("b",meta.metrics[key]),el("p",desc));
 }
 content.append(el("p","按完整自然月对比。降额和增额按绝对变化量排序，未按变动百分比排序。"));
};
$("source").onclick=()=>{
 openDialog("零售模拟库");
 content.append(el("p","数据由固定种子生成，共 23,366 笔模拟订单，覆盖福州、厦门、泉州的 9 个销售网点和 10 款商品。"),
 el("p","可选 2026 年 6 至 11 月，5 月仅用于 6 月的环比。每次只分析一个月份和一个指标。"),
 el("p","当前使用 "+meta.db+"。"+(meta.model?"可选模型 "+meta.model+"。":"当前使用本地规则解析。")),
 el("p",window.ledgerDemo?"在线版使用浏览器规则。完整源码提供 FastAPI 和本地 Qwen3 4B。选择示例开始新查询。":"点击下方任一示例可重新开始查询。"));
 for(const q of meta.examples)content.append(button(q,()=>{modal.close();ask(q,true)},"row"));
};
$("history").onclick=()=>{
 openDialog("查询记录");
 for(const item of past){
  const p=item.plan;
  const scope=dimensions.map(k=>p[k]).filter(Boolean).join(" · ");
  const b=button(item.label,()=>{modal.close();result=item;$("input").value="";$("error").hidden=true;render()},"row");
  b.append(el("div",[p.month+" 月",scope,meta.metrics[p.metric],"按"+meta.groups[p.group]].filter(Boolean).join("　"),"change"));
  content.append(b);
 }
 content.append(button("恢复初始分析",()=>{modal.close();load("plan",meta.default,meta.examples[0])},"link"));
};
function render(){
 const p=result.plan;
 $("result").hidden=false; $("export").hidden=false;
 $("period").replaceChildren(icon("calendar"),"2026 年 "+p.month+" 月 ⌄");
 $("db").textContent=result.engine+" · "+result.count+" 行聚合结果";
 $("group").value=p.group;
 $("sort").value=p.sort;
 $("scope").replaceChildren();
 for(const k of dimensions){
  if(p[k])$("scope").append(button(p[k]+" ×",()=>change({[k]:""},"移除"+p[k]+"筛选")));
 }
 $("scope").hidden=!$("scope").children.length;
 if(!$("scope").hidden)$("scope").append(button("清空筛选",()=>change({city:"",product:"",category:"",channel:""},"全店"),"link"));
 $("input").placeholder=result.label+"　·　可继续追问";
 $("summary").textContent=result.summary;
 $("note").textContent=result.trace?.warning||"";
 $("metrics").replaceChildren();
 for(const k of ["sales","orders","aov","profit","refund"]){
  const a=result.current[k],b=result.prior[k];
  const growth=b>0&&a!=null?(a-b)/b:null;
  const card=button("",()=>change({metric:k},"查看"+meta.metrics[k]),"metric"+(p.metric===k?" chosen":""));
  card.setAttribute("aria-pressed",String(p.metric===k));
  const name=el("span",meta.metrics[k],"name");
  name.append(icon(k));
  const value=el("span",amount(a,k),"big");
  if(k!=="orders")value.prepend(el("b","¥"));
  else value.append(el("b"," 单"));
  const changeText=el("span","环比","change");
  changeText.append(el("em",pct(growth),direction(growth)));
  card.append(name,value,changeText);
  $("metrics").append(card);
 }
 if(p.metric==="aov")cumulative=false;
 $("acc").hidden=p.metric==="aov";
 renderTrend();
 renderRanks();
 renderTable();
 renderTrace();
 selectTab(false);
}
function renderTrend(){
 const p=result.plan;
 const unit=p.metric==="orders"?"单":"元";
 $("trendTitle").textContent=meta.metrics[p.metric]+"趋势";
 $("legend").replaceChildren();
 for(const m of [p.month,p.month-1]){
  const label=el("span",m+" 月");label.prepend(el("i"));$("legend").append(label);
 }
 $("legend").append(el("span","单位（"+unit+"）"));
 $("day").classList.toggle("active",!cumulative);
 $("acc").classList.toggle("active",cumulative);
 if(!chart){
  chart=echarts.init($("trend"));
  new ResizeObserver(()=>chart.resize()).observe($("trend"));
 }
 const days=Math.max(...result.series.map(arr=>arr.length));
 const lines=result.series.map((values,index)=>{
  let sum=0;
  const data=values.map(n=>{
   if(n==null)return null;
   sum+=n;
   return (cumulative?sum:n)/(p.metric==="orders"?1:100);
  });
  return {
   type:"line",name:(p.month-index)+" 月",data,symbol:"circle",symbolSize:6,showSymbol:false,
   lineStyle:{width:index?2:2.7,type:index?"dashed":"solid"},smooth:.15,
   areaStyle:index?undefined:{color:new echarts.graphic.LinearGradient(0,0,0,1,[{offset:0,color:"#00998136"},{offset:1,color:"#00998102"}])}
  };
 });
 chart.setOption({
  animation:false,color:["#008675","#9baec3"],
  grid:{left:5,right:17,top:18,bottom:5,containLabel:true},
  tooltip:{trigger:"axis",valueFormatter:v=>v==null?"—":v.toLocaleString("zh-CN",{maximumFractionDigits:2})+" "+unit},
  xAxis:{type:"category",boundaryGap:false,data:Array.from({length:days},(_,i)=>(i+1)+" 日"),
    axisLine:{show:false},axisTick:{show:false},axisLabel:{color:"#758493",margin:13,interval:(_,s)=>[1,5,10,15,20,25,30].includes(parseInt(s))}},
  yAxis:{type:"value",splitNumber:4,axisLabel:{color:"#758493",formatter:v=>Math.abs(v)>=10000?+(v/10000).toFixed(1)+"万":v},splitLine:{lineStyle:{type:"dashed",color:"#e1e9ee"}}},
  series:lines
 },true);
}
$("day").onclick=()=>{cumulative=false;renderTrend()};
$("acc").onclick=()=>{cumulative=true;renderTrend()};
function renderRanks(){
 const p=result.plan;
 const value=p.sort==="value";
 const field=value?"value":"delta";
 const rows=result.rows.filter(row=>result.focus.includes(row.name)).slice(0,5);
 const high=Math.max(1,...rows.map(r=>Math.abs(r[field])));
 $("rankTitle").textContent=meta.groups[p.group]+(value?"排名":p.sort==="fall"?"降额排名":"增额排名");
 if(p.metric==="orders"&&!value)$("rankTitle").textContent=meta.groups[p.group]+(p.sort==="fall"?"减单排名":"增单排名");
 $("rankCaption").textContent=meta.metrics[p.metric]+(value?"":"较上月变化")+"（"+(p.metric==="orders"?"单":"元")+"）";
 $("bars").replaceChildren();
 if(!rows.length)$("bars").append(el("p","当前筛选下没有符合方向的分组。"));
 for(const r of rows){
  const line=el("div",undefined,"baritem");
  const track=el("div",undefined,"track");
  const bar=el("i",undefined,r[field]<0?"neg":"");
  bar.style.width=Math.abs(r[field])/high*100+"%";
  track.append(bar);
  line.append(el("span",r.name),track,el("b",amount(r[field],p.metric,!value),value?"":direction(r[field])));
  $("bars").append(line);
 }
 $("attribution").textContent=result.focus.length>5?"展示前 5 项，共选中 "+result.focus.length+" 项":"选中 "+rows.length+" 项，共 "+result.rows.length+" 项";
}
function renderTable(){
 const p=result.plan;
 const unit=p.metric==="orders"?"单":"元";
 const head=el("tr");
 for(const label of [meta.groups[p.group],p.month+" 月（"+unit+"）",(p.month-1)+" 月（"+unit+"）","变化量","环比"]){
  head.append(el("th",label));
 }
 document.querySelector("thead").replaceChildren(head);
 const body=document.querySelector("tbody");
 body.replaceChildren();
 for(const r of result.rows){
  const line=el("tr"), first=el("td",r.name);
  if(result.focus.includes(r.name)&&result.focus.length<result.rows.length)first.append(el("small","入选"));
  line.append(first,el("td",amount(r.value,p.metric)),el("td",amount(r.before,p.metric)),el("td",amount(r.delta,p.metric,true),direction(r.delta)),el("td",pct(r.rate),direction(r.rate)));
  body.append(line);
 }
}
function renderTrace(){
 const p=result.plan;
 const trace=result.trace;
 const method=trace?(trace.proposed?"模型提案 + 参数校验":(window.ledgerDemo?"浏览器规则":"本地规则")):"结构化筛选";
 $("definition").textContent=meta.definitions[p.metric];
 $("steps").textContent=[result.label,method,meta.groups[p.group]+"分组",meta.sorts[p.sort],result.engine+" 只读查询",result.count+" 行",result.elapsed+" ms"].join("　/　");
 $("sql").textContent=result.sql;
 $("params").textContent="绑定参数　"+result.params.join("，")+"。金额字段以分为单位。";
 $("trace").textContent=JSON.stringify({解析记录:trace,执行计划:p},null,2);
}
function selectTab(sql,scroll=false){
 $("dataTable").hidden=sql;
 $("queryInfo").hidden=!sql;
 $("sort").hidden=sql;
 $("tableTab").classList.toggle("selected",!sql);
 $("sqlTab").classList.toggle("selected",sql);
 if(scroll)$("records").scrollIntoView({behavior:"smooth",block:"start"});
}
$("details").onclick=()=>selectTab(false,true);
$("basis").onclick=()=>selectTab(true,true);
$("tableTab").onclick=()=>selectTab(false);
$("sqlTab").onclick=()=>selectTab(true);
async function boot(){
 locked(true);
 meta=await request("meta");
 const modes={rules:window.ledgerDemo?"浏览器规则":"本地规则"};
 if(meta.model)modes.model=meta.remote?"远程模型":meta.model.includes("qwen3")?"Qwen3 4B":"本地模型";
 options($("mode"),modes,meta.model&&!meta.remote?"model":"rules");
 if(window.ledgerDemo){
   $("mode").hidden=true;
   const badge=el("span","浏览器规则","runtime-name");
   badge.title="使用浏览器规则解析中文问题。本地完整版支持 Qwen3 4B。";
   $("submit").before(badge);
 }
 options($("group"),meta.groups,"product");
 options($("sort"),meta.sorts,"fall");
 showSuggestions();
 locked(false);
 await load("plan",meta.default,meta.examples[0]);
}
boot().catch(reportError);
