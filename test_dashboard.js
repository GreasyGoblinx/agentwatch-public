// Synthetic UI checks. Run with node test_dashboard.js, no server required.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const html = fs.readFileSync(__dirname + '/index.html','utf8');
const source = html.split('<script>')[1].split('</script>')[0];
for (const id of ['provider','shareProvider']) {
  const options = html.split('<select id="'+id+'"')[1].split('</select>')[0];
  assert.deepEqual(Array.from(options.matchAll(/<option[^>]*>([^<]+)/g),m=>m[1]),
    ['All providers','Claude','Codex','Gemini','Local AI']);
}
const notices = [];
const element = {contains:()=>false,value:'',append:b=>notices.push(b),setAttribute(){}};
const document = {
  getElementById:()=>element, addEventListener(){}, createElement:()=>({dataset:{}})
};
const run = new Function('document','setTimeout','assert','notices','localStorage',
  source.slice(0,source.lastIndexOf('soundButton();togglePause();')) + `
  const lead={id:'a',role:'Lead',provider:'Codex',started:1,status:'Active',task:'Design dashboard',events:[],files:[]};
  const registry=new Set(['ESB MOD','fnaf','DOWNFALL']);
  const reply=(status,type)=>({status,ok:status===200,headers:{get:()=>type}});
  assert.equal(feedError(reply(200,'application/json')),'');
  assert.match(feedError({type:'opaqueredirect'}),/Sign-in/);
  assert.match(feedError(reply(200,'text/html')),/Sign-in/);
  assert.match(feedError(reply(403,'text/html')),/Access denied/);
  assert.match(feedError(reply(503,'text/html')),/503/);
  refreshTitles({'ESB MOD':'After Hours',fnaf:'STILLWATER'},'',registry);
  assert.equal(normalize({...lead,project:'ESB MOD'}).project,'After Hours (ESB MOD)');
  assert.equal(projectLabel('fnaf'),'STILLWATER (fnaf)');
  assert.equal(projectLabel('DOWNFALL'),'DOWNFALL');
  assert.equal(projectLabel(projectLabel('ESB MOD')),'After Hours (ESB MOD)');
  assert.equal(refreshTitles({'ESB MOD':'Dawn'},'After Hours (ESB MOD)',registry),'Dawn (ESB MOD)');
  assert.equal(projectKey('Dawn (ESB MOD)'),'ESB MOD');
  assert.equal(refreshTitles({},'Dawn (ESB MOD)',registry),'ESB MOD');
  assert.equal(refreshTitles({fnaf:'New title'},'Old title (fnaf)',registry),'New title (fnaf)');
  const child={...lead,id:'b',parent:'a',role:'Designer',status:'Done',events:[
    {kind:'finish',text:'Finished',time:11},{kind:'result',text:'Ready',time:10}
  ]};
  const interrupted={...child,id:'c',status:'Stopped',events:[{kind:'finish',text:'Turn interrupted',time:11}]};
  const inferred={...lead,status:'Done'};
  assert.equal(normalize(inferred).status,'Unknown');
  assign(lead);assign(child);assign(interrupted);
  assert.match(hero(taskGroups([lead],[])[0]),/moving/);
  agents=[lead,child,interrupted];byId=new Map(agents.map(a=>[a.id,a]));

  for(const [role,expected] of [['Sound','Sound'],['Motion','Animation'],['Blenderqa','Testing'],['Quietui','Interface'],['Developer','Coding'],['Grading','Visual effects']]){
    const agent={...child,role};
    assign(agent);
    assert.equal(agent.team,expected);
  }
  const review={...child,provider:'Gemini',role:'External reviewer',task:'Animation review'};
  assign(review);assert.equal(review.team,'Animation');
  assert.equal(workLine(review,null),'Animation review');
  assert.equal(brief('Fix playback. More information follows.'),'Fix playback.');
  assert.ok(brief('word '.repeat(50),68).length<=68);
  lead.goal={status:'active',started:1,title:'Ship the update'};
  assert.equal(goalWorkers(lead,[...agents,{...child,started:0}]).length,2);
  lead.goal.milestones=[{title:'Design',state:'done'},{title:'Review',state:'doing'},{title:'Publish',state:'left'}];
  goals();assert.match(elementHTML(),/1 . 3/);
  assert.match(elementHTML(),/Left to confirm/);
  assert.match(elementHTML(),/In progress/);
  assert.match(elementHTML(),/Confirmed milestones/);
  interrupted.status='Done';goals();assert.match(elementHTML(),/1 . 3/);
  assert.match(elementHTML(),/2 . 2 workers finished/);
  lead.goal.milestones[1].state='done';goals();assert.match(elementHTML(),/2 . 3/);
  lead.goal.milestones=[];goals();assert.match(elementHTML(),/No milestone breakdown/);
  assert.doesNotMatch(elementHTML(),/role="progressbar"/);
  lead.goal.status='last_seen';lead.goal.lastSeen=8;
  goals();assert.equal(elementHTML(),'');
  goals(true);assert.match(elementHTML(),/No current goal record/);
  const project={...lead,project:'Sample',events:[{kind:'update',time:10,text:'Building'}]};
  const helper={...child,project:'Sample',status:'Active',events:[{kind:'tool',time:11,text:'Checking files'}]};
  const first=currentActivity([project,helper]);
  assert.match(first,/2 active/);
  assert.match(first,/Checking files/);
  helper.status='Done';
  project.events.unshift({kind:'update',time:12,text:'Checking output'});
  const second=currentActivity([project,helper]);
  assert.match(second,/1 active/);
  assert.match(second,/Checking output/);
  assert.doesNotMatch(second,/Checking files/);
  assert.match(currentActivity([helper]),/No active agents/);
  assert.match(currentActivity([]),/No matching activity/);
  interrupted.status='Stopped';delete lead.goal;
  function elementHTML(){return document.getElementById('goals').innerHTML}
  const items=completed(timeline(agents));
  assert.equal(items.length,1);
  assert.equal(items[0].result,'Ready');
  const [group]=taskGroups(agents,items);
  assert.ok(hero(group).includes('1 / 2 workers done'));
  assert.ok(hero(group).includes('Ready'));
  const nested={...lead,id:'d',started:3,parent:'b',role:'Reviewer'};
  assign(nested);
  const [tree]=taskGroups([...agents,nested],items);
  assert.equal(tree.members.length,3);
  assert.match(hero(tree),/via Chito/);
  const follow={...lead,started:15};
  const split=taskGroups([follow,child],items);
  assert.equal(split.find(g=>g.a===follow).members.length,0);
  const old={a:follow,e:{time:14},start:1,result:'Earlier'};
  const turns=taskGroups([follow,child],[...items,old]);
  assert.equal(turns.find(g=>g.item===old).members.length,1);
  assert.equal(turns.find(g=>g.a===follow&&!g.item).members.length,0);
  assert.equal(cast.length,1414);
  assert.equal(new Set(cast.map(n=>n.toLowerCase())).size,cast.length);
  assert.equal(new Set(guestCast.map(row=>row[2])).size,1280);
  aliases.clear();
  localStorage.awCast=JSON.stringify([['agent-0',0],['agent-1',134],['agent-2',320],['agent-3',320]]);


  const many=Array.from({length:cast.length},(_,i)=>({...lead,id:'agent-'+i}));
  roster(many);
  assert.equal(new Set(many.map(a=>a.alias)).size,cast.length);
  assert.equal(new Set(many.map(a=>face(a))).size,cast.length);
  assert.equal(many[0].alias,'Goku');
  assert.equal(many[1].alias,'Lelouch Lamperouge');
  assert.match(face(many[2]),/cast.jpg/);
  assert.ok(many.every(a=>!!series(a.pic)&&!face(a).includes('<svg')));
  assert.equal(new Set(many.map(a=>face(a).split('style="')[1])).size,cast.length);
  const names=many.map(a=>a.alias);
  aliases.clear();roster([...many].reverse());
  assert.deepEqual(many.map(a=>a.alias),names);
  const again={...child,status:'Active',started:12};
  const [reopened]=taskGroups([lead,again],[{...items[0],a:again}]);
  assert.equal(reopened.members.length,1);
  assert.match(hero(reopened),/0 . 1 workers done/);
  assert.match(hero(reopened),/Earlier . Ready/);
  const [repeated]=taskGroups([lead,child],[...items,{...items[0],start:12,e:{time:14},result:'New result'}]);
  assert.equal(repeated.members.length,1);
  assert.match(hero(repeated),/New result/);
  assert.match(hero(repeated),/Earlier . Ready/);
  alerts(items);assert.equal(notices.length,0);
  lastSync=12;
  child.events.unshift({kind:'finish',text:'Finished',time:13},{kind:'result',text:'Revised',time:12});
  alerts(completed(timeline(agents)));
  alerts(completed(timeline(agents)));
  assert.equal(notices.length,1);
  assert.equal(results.size,2);
  assert.match(notices[0].innerHTML,/Revised/);
  assert.equal(completed(timeline([{...lead,provider:'Gemini',events:[{kind:'done',text:'Review returned',time:15}]}])).length,1);
  now=1000;
  usageFields=['input','cached','output','calls','commands','finishes','errors','edits','images','samples'];
  const row=t=>[t,100,75,20,2,1,0,0,0,0,1];
  const windowData=measure([{usage:[940,941,1000,1001].map(row)},{provider:'Gemini'}],60);
  assert.equal(windowData.covered,1);
  assert.equal(windowData.totals.tokens,240);
  assert.equal(windowData.totals.fresh,50);
  assert.equal(windowData.series.tokens[0],120);
  assert.equal(windowData.series.tokens[29],120);
  assert.equal(windowData.series.calls.reduce((x,y)=>x+y),4);
  assert.equal(measure([{provider:'Gemini'}]).covered,0);
  const batch=[{...lead,started:990},...Array(4).fill({...child,started:900,last:930})];
  assert.equal(crewForecast(batch),1020);
  assert.equal(crewForecast(batch.slice(0,4)),null);
  const title='I will check the audio.';
  const focus={title:'Make music',latest:title,milestones:[{title,state:'left'}]};
  assert.doesNotMatch(focusPanel(lead,focus,[]),/>Next</);
  assert.match(currentActivity([{...lead,focus,events:[{time:999,text:'Testing'}]}]),/Make music/);
  const revised={...lead,focus:{title:'Keep the palette.'},opening:'I will keep the palette. I will test the camera, then fix motion.'};
  assert.equal(objective(revised),'Test the camera, then fix motion.');
  assert.equal(objective({...revised,opening:'I will keep the palette.'}),'Keep the palette.');
  assert.ok(eventMatches({kind:'image'},'files'));
  assert.ok(eventMatches({kind:'finish',text:'Turn interrupted'},'issues'));
  assert.ok(!eventMatches({kind:'finish',text:'Turn interrupted'},'finished'));
  assert.ok(!eventMatches({kind:'tool'},'progress'));
  assert.ok(eventMatches({kind:'update'},'progress'));
  assert.match(agentUsage({...lead,usage:[row(999)]}),/25<.b> fresh input/);
  assert.match(agentUsage({...lead,provider:'Gemini'}),/No token reports/);
  assert.equal(workingRows([{...child,status:'Done'}]),'');
  assert.match(workingRows([{...child,status:'Active',last:999}]),/working/);
  assert.match(spark([1],300),/10s/);
  assert.equal(windowData.series.fresh[29],25);
  assert.equal(windowData.series.cached[29],75);
  quotaView({at:999,windows:{10080:{used:20,reset:24000}}});
  assert.match(elementHTML(),/80%/);
  assert.match(elementHTML(),/5-hour limit unreported/);
  quotaView({at:1,windows:{300:{used:70,reset:3000,rate:3,span:1800,exhaust:2400}}});
  assert.match(elementHTML(),/Forecast paused/);
  quotaView({}, {Gemini:{at:999,windows:{10080:{used:16.25,reset:4000}}},
                 Claude:{at:999,windows:{10080:{used:10,reset:5000}}}});
  assert.match(elementHTML(),/Gemini.*83.75%/);
  assert.match(elementHTML(),/Claude.*90%/);
  quotaView({}, {}, {Gemini:{state:'burn',rate:3.5,span:1200,exhaust:4600,samples:[[100,10,5000],[999,11,5000]]},Claude:{state:'reset',rate:1,span:600}});
  assert.ok(elementHTML().includes('3.5 pts/h'));
  assert.match(elementHTML(),/Empty in ~/);
  assert.match(elementHTML(),/Resets before empty/);
  assert.equal(elementHTML().split('class="weekChart"').length-1,3);
  assert.equal(weekChart('Claude',[[200,90,300],[400,1,6000]]).split('<circle').length-1,3);
  assert.doesNotMatch(elementHTML(),/NaN|undefined/);
  usageModels=['gpt-6.3-astra','gpt-6.2-sol'];
  usageFields.push(...Object.keys(toolLabels),...Object.keys(commandLabels));
  const measured=(time,model)=>[...row(time),2,0,0,0,0,0,0,1,0,0,0,0,0,0,0,model];
  const switched={...lead,team:'Testing',usage:[measured(940,0),measured(941,0),measured(1000,1),measured(1001,1)],reviews:[[980,'gemini-4-neon-xhigh']]};
  const reviewed={...child,provider:'Gemini',model:'gemini-4-neon-low',status:'Done',last:999};
  const matrixRows=workRows([switched,reviewed],60,'calls');
  assert.equal(matrixRows.length,4);
  assert.equal(sumField(matrixRows,'calls'),4);
  assert.equal(sumField(matrixRows,'finishes'),2);
  assert.equal(sumField(matrixRows,'checks'),2);
  assert.equal(sumField(matrixRows,'fresh'),50);
  assert.equal(sumField(matrixRows,'output'),40);
  assert.equal(matrixRows[0].bins[0],2);
  assert.equal(matrixRows[1].bins[35],2);
  usageModels.push('gemini-4-neon-xhigh','claude-sonnet');
  for(const [i,provider] of [[2,'Gemini'],[3,'Claude']]){
    const usage=measured(999,i); usage[6]=1;
    const native={...reviewed,provider,usage:[usage],totals:{[usageModels[i]]:usage.slice(1,-1)}};
    for(const seconds of [60,0]){
      const records=workRows([native],seconds,'finishes');
      assert.equal(records.length,1);
      assert.equal(records[0].model,usageModels[i]);
      assert.equal(records[0].finishes,1);
      assert.equal(records[0].output,20);
    }
  }
  const rankedModels=buckets(matrixRows,'model','calls');
  assert.equal(rankedModels.find(g=>g.name===usageModels[0]).n,2);
  assert.equal(rankedModels.find(g=>g.name===usageModels[1]).n,2);
  assert.equal(sumField(buckets(matrixRows,'role','calls'),'n'),4);
  assert.match(pie(rankedModels,'model','By model','calls'),/50%/);
  assert.doesNotMatch(pie([],'model','By model','calls'),/NaN|Infinity/);
  assert.equal(modelLabel(usageModels[0]),'Astra 6.3');
  assert.equal(modelLabel('gemini-4-neon-xhigh'),'Gemini Neon XHigh');
  for(const field of ['calls','commands','finishes','checks','output','fresh','cached','builds','images','edits']){
    const chartRows=workRows([switched,reviewed],60,field);
    const count=sumField(chartRows,field);
    assert.equal(chartRows.flatMap(r=>r.bins).reduce((a,b)=>a+b,0),count);
    assert.equal(sumField(buckets(chartRows,'model',field),'n'),count);
  }
  const elements=new Map();
  document.getElementById=id=>{
    if(!elements.has(id))elements.set(id,{value:'',contains:()=>false});
    return elements.get(id);
  };
  view='models';
  $('metric').value='output';
  $('metric').selectedOptions=[{text:'Output tokens'}];
  const sample=measured(999,2);
  agents=[{...reviewed,model:usageModels[2],status:'Active',activity:'Testing',project:'Sandbox',usage:[sample],totals:{[usageModels[2]]:sample.slice(1,-1)}}];
  roster(agents);
  for(const win of ['86400','0']){
    $('range').value=win;
    modelView(agents);
    for(const id of ['sources','liveCrew','rings','modelRows','workerIndex'])assert.match($(id).innerHTML,/Gemini Neon XHigh/);
    assert.match($('sources').innerHTML,/Waiting for local Claude Code/);
    assert.doesNotMatch($('rings').innerHTML,/NaN|Infinity/);
  }
  assert.equal(modelLabel('claude-opus-5-6'),'Claude Opus 5.6');
  assert.equal(modelLabel('muse-glimmer-1.5:30b'),'Muse Glimmer 1.5 · 30B');
  assert.equal(modelLabel('qwen4-35b-a3b'),'Qwen 4 · 35B A3B');
  assert.deepEqual(Array.from($('sources').innerHTML.matchAll(/data-source="([^"]+)"/g),m=>m[1]),['Claude','Codex','Gemini','Local AI']);
  {
   const original=agents;
   agents=['Muse','Qwen','Custom','Claude'].map((provider,i)=>({...original[0],id:'test'+i,provider,local:i===2}));
   providerView(agents);
   assert.match($('sources').innerHTML,/data-source="Local AI".*?3 live/);
   $('provider').value='Local AI';
   assert.deepEqual(agents.filter(matches).map(a=>a.provider),['Muse','Qwen','Custom']);
   $('provider').value='';agents=original;
  }
  {
  const start=localHours('2026-03-12')[12],stamp=start+100;
  const raw=[100,80,10,2,1,1], prior=[400,100,30,4,2,2];
  const projects=[{project:'First',usage:[[stamp-300,...prior],[stamp,...raw]],hours:{[start]:raw,[start-3600]:prior},totals:{one:raw,two:prior}},
                  {project:'Second',usage:[[stamp-1,...raw]],hours:{[start]:raw},totals:{one:raw}}];
  const compare=(metric,range,pick=null)=>projectCounts(projects,metric,300,range,'recent',pick,stamp).rows;
  assert.equal(sumField(compare('new','18000'),'live'),60);
  assert.equal(sumField(compare('new','18000'),'history'),390);
  assert.equal(sumField(compare('new','week'),'history'),390);
  assert.equal(sumField(compare('total','all'),'history'),650);
  assert.equal(sumField(compare('calls','all',start-3600),'history'),4);
  assert.equal(sumField(compare('finishes','day',start),'history'),2);
  assert.equal(compare('cached','all')[0].byHour.at(-1),80);
  assert.doesNotMatch(sharePie([],'live','Empty','tokens'),/NaN|Infinity/);
  assert.equal(localHours('recent',stamp).length,24);
  now=stamp;
  agents=projects.map(a=>({...a,provider:'Codex',files:[]}));
  $('shareMetric').value='new';$('shareLive').value='300';$('shareRange').value='18000';
  $('shareDay').value='recent';$('shareProvider').value='Codex';
  projectShare();
  assert.match($('shareCompare').innerHTML,/50%/);
  assert.equal(($('hourBars').innerHTML.match(/data-hour=/g)||[]).length,24);
  }
  console.log('PASS project shares, cached tokens, rolling boundaries, hour selection and history');
  console.log('PASS model switching, grouped activity, time bins, helper completions and chart totals');
  console.log('PASS live activity, archived goals, roles, milestones, nested groups, follow-ups, 1,414 portraits, interruption, alerts, deduplication, history and Gemini');
`);
run(document,()=>{},assert,notices,{});





