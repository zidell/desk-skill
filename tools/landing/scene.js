// Deterministic illustration. Only the foreground settings window is scanned.
const $ = selector => document.querySelector(selector);
const icons = {
  'Wi-Fi':['#0986ef','M2 8Q12 0 22 8M5 12Q12 6 19 12M8 16Q12 12 16 16M12 20v-1'],
  Bluetooth:['#1872ef','M5 6L17 17L11 22V2L17 7L5 18'],
  '네트워크':['#167ef1','M2 12H22M12 2C5 5 5 19 12 22C19 19 19 5 12 2M12 2A10 10 0 1 0 12.1 2'],
  '알림':['#f03a48','M4 17H20L18 13V9A6 6 0 0 0 6 9V13ZM10 20Q12 23 14 20'],
  '사운드':['#ee365d','M3 9H7L12 4V20L7 15H3ZM16 8Q20 12 16 16M19 5Q25 12 19 19'],
  '집중 모드':['#7655eb','M10 3A9 9 0 1 0 21 15Q9 17 10 3Z'],
  '사용 시간':['#6859db','M5 3H19L6 21H18ZM5 21L19 3'],
  '캘린더':['#f04742','M3 6H21V21H3ZM3 10H21M7 3V7M17 3V7M8 15H11M15 15H16'],
  '메시지':['#29bf62','M4 16A10 8 0 1 1 9 19L3 21Z'],
  '메일':['#1686ec','M2 5H22V19H2ZM2 5L12 13L22 5'],
  '할 일 알림':['#ed9145','M4 6H5M9 6H20M4 12H5M9 12H20M4 18H5M9 18H20'],
  '디스플레이':['#485ee4','M2 4H22V17H2ZM12 17V20M8 21H16'],
  '정보':['#2680ea','M12 2A10 10 0 1 0 12.1 2M12 11V17M12 7V8'],
  '소프트웨어 업데이트':['#78869a','M20 7A9 9 0 1 0 21 15M20 2V8H14'],
  '저장 공간':['#6383a3','M3 14L6 4H18L21 14V20H3ZM3 14H21M16 17H18'],
  '기기 간 공유':['#2589e8','M4 18A10 10 0 1 1 20 18M8 15A6 6 0 1 1 16 15M12 14L8 21H16Z'],
  '시작 프로그램':['#67728d','M3 20Q3 13 12 13T21 20M12 3A4 4 0 1 0 12.1 3'],
  '날짜 및 시간':['#292f45','M12 2A10 10 0 1 0 12.1 2M12 6V12L16 15'],
  '언어 및 지역':['#2883d5','M2 12H22M12 2C5 5 5 19 12 22C19 19 19 5 12 2M12 2A10 10 0 1 0 12.1 2'],
  '접근성':['#2281db','M12 3V5M3 8L12 10L21 8M12 10V14L7 21M12 14L17 21'],
  '영상 통화':['#23c168','M3 6H15V18H3ZM15 10L22 6V18L15 14'],
  '검색':['','M10 3A7 7 0 1 0 10.1 3M15 15L22 22']
};
function icon(name) {
  const [color,path] = icons[name] || ['#818995','M12 2A10 10 0 1 0 12.1 2M12 8A4 4 0 1 0 12.1 8'];
  const svg = '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+path+'"/></svg>';
  return color ? '<span class="icon" style="color:'+color+'">'+svg+'</span>' : svg;
}
const general = ['Wi-Fi','Bluetooth','네트워크','알림','사운드','집중 모드','사용 시간','일반','디스플레이','접근성'];
const matches = ['알림','할 일 알림','사운드'];
const group = rows => '<div class="group">'+rows.join('')+'</div>';
function link(name, detail='', id='') {
  return '<div class="row" data-mark id="'+id+'">'+icon(name)+name+'<span class="end">'+detail+'</span><span class="arrow">›</span></div>';
}
function option(name, value, id='') {
  const control = typeof value === 'boolean'
    ? '<span data-mark id="'+id+'" class="toggle '+(value?'yes':'')+'"></span>'
    : '<span data-mark class="end">'+value+'　⌄</span>';
  return '<div class="row"><span data-text>'+name+'</span>'+control+'</div>';
}
function layout(step, time) {
  const query = time<4.1?'':time<4.32?'ㅇ':time<4.54?'아':time<4.76?'알':time<4.98?'알ㄹ':time<5.2?'알리':'알림';
  const focus = step===1 || step===2;
  const filtered = query === '알림';
  const list = filtered ? matches : general;
  $('nav').innerHTML = '<div class="heading"><span data-mark>☰</span> 설정</div>'+
    '<div data-mark id="search" class="search '+(focus?'focus':'')+'">'+icon('검색')+
    (focus?query+'<span class="caret"></span>':(query || '검색'))+'</div>'+
    (filtered?'<h2 data-text>검색 결과</h2>':'<div style="height:12px"></div>')+
    list.map(name=>'<div data-mark class="item '+(name===(step>=3?'알림':'일반')?'selected':'')+'" id="'+name+'">'+icon(name)+name+'</div>').join('');
  const title = step<3?'일반':step===3?'알림':'캘린더';
  const parent=step<4?'설정':'설정　/　알림';
  let page='<h1><span class="crumb" data-mark>'+parent+'　/</span>'+title+
    '<span class="tools"><span data-mark>⋯</span><span data-mark>×</span></span></h1>';
  if(step<3) {
    page+=group(['정보','소프트웨어 업데이트','저장 공간'].map(name=>link(name)))+
      '<h2 data-text>시스템</h2>'+group(['기기 간 공유','시작 프로그램','날짜 및 시간','언어 및 지역'].map(name=>link(name)));
  } else if(step===3) {
    page+=group([option('미리보기 표시','잠금 해제 시'),option('화면 공유 중 알림 허용',false)])+
      '<h2 data-text>앱 알림</h2>'+group([link('메시지','배너, 사운드'),link('메일','배너'),link('할 일 알림','배너, 사운드'),link('캘린더','배너, 사운드','calendar'),link('영상 통화','알림, 사운드')]);
  } else {
    page+=group([option('알림 허용',true)])+'<h2 data-text>알림 스타일</h2>'+
      group([option('알림 표시 방식','배너'),option('잠금 화면에 알림 표시',true),option('알림 목록에 표시',true),option('앱 아이콘에 배지 표시',true),option('알림 사운드 재생',step===4,'sound')])+
      '<h2 data-text>추가 옵션</h2>'+group([option('알림 그룹 설정','자동')]);
  }
  $('article').innerHTML=page;
}
const scenes = [
  [0,'search','검색 필드를 클릭합니다'],
  [3,'','검색 필드에 “알림”을 입력합니다'],
  [5.3,'알림','검색 결과에서 ‘알림’을 클릭합니다'],
  [8.2,'calendar','‘캘린더’를 클릭합니다'],
  [11.3,'sound','‘알림 사운드 재생’을 끕니다'],
  [14.6,'sound','알림은 켜 두고 소리만 껐습니다']
];
const request='캘린더 알림은 그대로 두고 소리만 꺼줘';
const clamp=x=>Math.max(0,Math.min(1,x));
const center = r => [r.x+r.width/2,r.y+r.height/2];
function elements() {
  const key=r=>Math.round(center(r)[1]/10);
  return [...document.querySelectorAll('main [data-mark], main [data-text]')].map(el=>({
    id:el.id, text:el.hasAttribute('data-text'), r:el.getBoundingClientRect()
  })).sort((a,b)=>key(a.r)-key(b.r)||a.r.x-b.r.x);
}
const positions=[[1070,676]];
const clicks=[];
for(const [step,[start,id]] of scenes.entries()) {
  layout(step,start);
  if(id) clicks[step]='desk click-el '+(elements().findIndex(el=>el.id===id)+1);
  positions.push(id?center($('#'+id).getBoundingClientRect()):positions.at(-1));
}
function renderSettings(time) {
  const step=scenes.findLastIndex(s=>time>=s[0]);
  const [start,id,action]=scenes[step];
  const elapsed=time-start, end=scenes[step+1]?.[0]??18;
  // Keep panel messages, target selection and clicks on their original timeline.
  const scanTime=elapsed-(step===0 ? .65 : .16);
  const scan=scanTime/.84;
  const sweepDuration=.28;
  const progress=clamp(scanTime/sweepDuration);
  layout(step,time);
  const boxes=elements();
  const target=boxes.findIndex(el=>el.id===(id || 'search'));
  const frame=$('main').getBoundingClientRect();
  const beam=frame.top+frame.height*progress;
  $('#beam').style.cssText='top:'+beam+'px;opacity:'+(scanTime<0?0:clamp(1-(scanTime-sweepDuration)/.16));
  const selected=scan>1.25;
  $('#marks').innerHTML=boxes.map(({r,text},i)=>{
    const delay=sweepDuration*(r.top-frame.top)/frame.height;
    const fadeIn=clamp((scanTime-delay)/.12);
    if(!fadeIn || (scan>1.75 && i!==target))return '';
    const chosen=selected && i===target;
    const color=chosen?'#f58209':text?'#e7b900':'#1474ee';
    const alpha=fadeIn*(chosen?(step===5?clamp(17.3-time):1):clamp((1.75-scan)*3));
    return '<div class="box" style="--c:'+color+';left:'+(r.x-3)+'px;top:'+(r.y-3)+'px;width:'+(r.width+6)+'px;height:'+(r.height+6)+'px;opacity:'+alpha+'">'+(text?'':'<b>'+(i+1)+'</b>')+'</div>';
  }).join('');
  const move=clamp((time-end+1.06)/.9);
  const k=move*move*(3-2*move);
  let [x,y]=positions[step].map((v,i)=>v+(positions[step+1][i]-v)*k);
  if(step===5) { x-=95*clamp((elapsed-.4)/.5); y+=20*clamp((elapsed-.4)/.5); }
  $('#pointer').style.cssText='left:'+(x-2)+'px;top:'+(y-2+Math.sin(k*Math.PI)*(step===1||step===5?0:30))+'px';
  const ring=(elapsed+.08)/.46;
  const diameter=32+ring*95;
  $('#pulse').style.cssText='left:'+x+'px;top:'+y+'px;width:'+diameter+'px;height:'+diameter+'px;opacity:'+(step!==0&&step!==2?clamp(1-ring):0);
  const reading='화면 보는 중 · 설정';
  const result='읽은 요소 '+boxes.length+'개';
  const previous=step?scenes[step-1][2]:request;
  const message=step===5? action : (id?'#'+(target+1)+'　':'')+action;
  $('#panel small').textContent=scan<1?previous:scan<1.25?reading:step===5?request:result;
  $('#panel strong').textContent=scan<1?reading:scan<1.25?result:message;
}
const introSeconds=4;
const returnAt=introSeconds+18;
const duration=returnAt+6;
const calls=[
  ['desk see','설정 창 인식'],
  [clicks[0],'검색 필드 클릭'],
  ['desk type "알림"','검색어 입력'],
  [clicks[2],'검색 결과에서 알림 선택'],
  [clicks[3],'캘린더 선택'],
  [clicks[4],'알림 사운드 재생 끄기'],
  ['desk see','알림 켜짐 · 소리 꺼짐 확인'],
  ['desk end','화면 제어 종료']
];
$('#calls').innerHTML=calls.map(([cmd,detail])=>
  '<div><b>✓</b> <code>'+cmd+'</code><span>'+detail+'</span></div>').join('');
const answer='캘린더 알림은 그대로 두고 알림 소리만 껐습니다.';
$('#request').textContent=request;
function render(time) {
  const elapsed=time-returnAt;
  const finished=elapsed>=0;
  const transition=finished?clamp(1-elapsed/.35):clamp((time-introSeconds+.35)/.35);
  const mix=transition*transition*(3-2*transition);
  renderSettings(Math.min(returnAt-introSeconds,Math.max(0,time-introSeconds)));
  for(const node of document.querySelectorAll('header,main,#pointer,#panel')) {
    node.style.opacity=mix;
  }
  const terminal=$('#terminal');
  terminal.hidden=mix===1;
  if(!terminal.hidden) {
    terminal.classList.toggle('finished',finished);
    $('#history').hidden=!finished;
    $('#answer span').textContent=answer.slice(0,Math.floor(clamp((elapsed-1.1)/1.2)*answer.length));
    $('#answer').style.opacity=elapsed<1.1?0:1;
    terminal.style.opacity=1-mix;
    terminal.style.transform='translateY('+mix*28+'px)';
    $('#typed').textContent=request.slice(0,Math.floor(clamp((time-.25)/1.95)*request.length));
    $('#typed').style.setProperty('--blink',time<2.55 && (time>.25 || time<.15)?1:0);
    $('#reply').style.opacity=clamp((time-2.55)/.16);
  }
}
render(0);
