(() => {
  'use strict';
  const select = s => document.querySelector(s);
  const all = s => Array.from(document.querySelectorAll(s));
  const buttons = all('#steps button');
  const projects = all('a.project');
  const feature = [
    ['terrain','SCENARIO_MODEL',select('#feature-text p').textContent],
    ['evidence','EVIDENCE_REVIEW','Check a quote and approve the claim it supports. Issue a revision to see what changes downstream.'],
    ['spec','SPEC_COMPILE','Build a product brief, resolve competing constraints and export a set of testable acceptance criteria.']
  ];
  const art = select('#hero-art');
  const hero = document.createElement('canvas');
  const context = hero.getContext('2d');
  art.append(hero);
  let slide;
  function show(index) {
    slide=(index+feature.length)%feature.length;
    const [name,id,summary]=feature[slide];
    const src=select('canvas[data-art="'+name+'"]');
    hero.width=src.width;
    hero.height=src.height;
    context.drawImage(src,0,0);
    art.classList.toggle('alt',slide!==0);
    buttons.forEach((b,i)=>b.setAttribute('aria-pressed',i===slide));
    select('h1').textContent=buttons[slide].getAttribute("aria-label");
    select('#feature-text p').textContent=summary;
    select('#feature-open').href=src.closest('a').href;
    select('#feature-skill').href='#skill-explorer/SKILL_'+id;
  }
  show(0);
  buttons.forEach((b,i)=>b.onclick=()=>show(i));
  all('.pager > button').forEach((b,i)=>b.onclick=()=>show(slide+(i?1:-1)));
  function group(selector,change){
    const list=all(selector);
    list.forEach((button,i)=>button.onclick=()=>{
      list.forEach(b=>b.setAttribute('aria-pressed',b===button));
      change(button.textContent,i);
    });
  }
  group('.filters button',(group,index)=>{
    for(const card of projects) card.hidden=index!==0 && card.dataset.group!==group;
    select('.library-head h2 span').textContent=projects.filter(a=>!a.hidden).length;
  });
  group('.views button',(_,i)=>select('#projects').classList.toggle('compact',i===1));
  const guide=select('#guide');
  select('#guide-btn').onclick=()=>guide.showModal();
  guide.addEventListener('click',e=>{if(e.target.closest('a')) guide.close()});
})();
