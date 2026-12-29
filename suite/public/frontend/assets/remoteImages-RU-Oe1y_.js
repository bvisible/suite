import{b as e}from"./reactivity.esm-bundler-DtcXieVE.js";import{u as t}from"./runtime-core.esm-bundler-DLHCRlMc.js";import{c as n,t as r}from"./api-NY_RFvYo.js";import{a as i}from"./user-3ibOAYi7.js";import{S as a,c as o}from"./utils-dNRdcmiv.js";import{d as s,o as c,t as l}from"./sanitizeEmail-iCZfCLQe.js";import{t as u}from"./data-saver-CN817jXY.js";import{u as d}from"./datetime-ByBGa5KW.js";var f=e(new Map),p=(e,t)=>`${e}|${t}`,ee=(e,t)=>f.has(p(e,t)),m=(e,t)=>{for(let n of t){let t=p(e,n.id);f.get(t)?.clipped===0&&n.clipped||f.set(t,n)}},h=new Map,g=async(e,t,{full:i=!1}={})=>{let a=t.filter(t=>{let n=f.get(p(e,t));return!n||i&&n.clipped}),o=a.flatMap(t=>{let n=h.get(p(e,t)+(i?`:full`:``));return n?[n]:[]}),s=a.filter(t=>!h.has(p(e,t)+(i?`:full`:``)));for(let t=0;t<s.length;t+=50){let a=s.slice(t,t+50),c={account:e,ids:a,full:i},l=r.query(n.mail.messages.read,c).then(t=>m(e,t)).finally(()=>a.forEach(t=>h.delete(p(e,t)+(i?`:full`:``))));a.forEach(t=>h.set(p(e,t)+(i?`:full`:``),l)),o.push(l)}await Promise.all(o)},_=(e,t,n)=>t.map(t=>({mailbox:p(e,t),mailbox_id:t,mailbox_name:n.get(t)??``})),v=(e,t,n,r)=>({name:p(e,n.id),id:n.id,thread_id:t,from_name:``,from_email:``,received_at:n.received_at,mailboxes:_(e,n.mailbox_ids,r),seen:n.seen,junk:n.junk,flagged:n.flagged,draft:n.draft}),y=e=>({...e,filename:e.filename??``,disposition:e.disposition??``,cid:e.cid??``,file_url:null}),b=e=>({message_id:e?.message_id??``,in_reply_to:e?.in_reply_to??null,from_name:e?.from_name??``,from_email:e?.from_email??``,subject:e?.subject??``,preview:e?.preview??``,html_body:e?.html_body??``,text_body:e?.text_body??``,recipients:e?.recipients.map(e=>({...e}))??[],reply_to:e?.reply_to.map(e=>({...e,display_name:e.display_name??``}))??[],attachments:e?.attachments.map(y)??[],dsn_blob_id:e?.dsn_blob_id??null,cannot_react:e?.cannot_react,mailing_list:e?.mailing_list,user_image:e?.user_image??void 0,has_body:+!!e,clipped:e?.clipped??0}),x=(e,t,n,r)=>({name:f.get(p(e,n.id))?.name||p(e,n.id),id:n.id,thread_id:t,received_at:n.received_at,draft:n.draft,flagged:n.flagged,seen:n.seen,junk:n.junk,unscreened:n.unscreened,pinned_in:n.pinned_in??[],mailboxes:_(e,n.mailbox_ids,r),duplicates:n.duplicates?.map(n=>v(e,t,n,r)),reactions:n.reactions,...b(f.get(p(e,n.id)))}),S=(e,t)=>{if(t.has_body!==0&&!t.clipped)return;let n=f.get(p(e,t.id));!n||t.has_body!==0&&n.clipped||Object.assign(t,b(n))},C=2,w=8,T=new Set,E=new Map,D=e=>`${e.account}|${e.thread_id}|${e.view??``}`,O=()=>{for(let[e,t]of E){if(T.size>=C)return;E.delete(e),T.add(e),r.query(n.mail.threads.open,t,{cache:`prefer`}).then(e=>m(t.account,e.messages)).catch(()=>{}).finally(()=>{T.delete(e),O()})}},k=e=>{let t=D(e);if(!(u()||T.has(t))){for(E.delete(t),E.set(t,e);E.size>w;)E.delete(E.keys().next().value);O()}},A=`/api/method/suite.mail.api.mail.get_attachment`,j=()=>[`default-src 'none'`,`img-src ${window.location.origin}${A} data: blob:`,`font-src data: blob:`,`style-src 'unsafe-inline'`],M=(e,t)=>`<meta http-equiv="Content-Security-Policy" content="${[...e?j():[],`script-src ${t?`'nonce-${t}'`:`'none'`}`,`object-src 'none'`,`base-uri 'none'`,`form-action 'none'`].join(`; `)}">${e?`<meta http-equiv="x-dns-prefetch-control" content="off">`:``}`,N=()=>btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(16)))),P=`frappe_mail_embed`,F=`.${P}`,I=/^(?:(?::root|html)(?![\w-])\s*>?\s*)*body(?![\w-])|^(?::root|html)(?![\w-])(?:\s*>?\s*(?::root|html)(?![\w-]))*/i,L=e=>{let t=e.trim();if(!t)return t;let n=t.replace(I,`${F} `).trim();return n===t?`${F} ${t}`:n.replace(RegExp(`^${F} (?=[.:#[]|$)`),F)},R=e=>{let t=[],n=0,r=``,i=!1,a=``;for(let o of e){if(i)i=!1;else if(o===`\\`)i=!0;else if(r)o===r&&(r=``);else if(o===`"`||o===`'`)r=o;else if(o===`(`||o===`[`)n++;else if(o===`)`||o===`]`)n--;else if(o===`,`&&n===0){t.push(a),a=``;continue}a+=o}return t.push(a),t},z=1,B=e=>Array.from(e).map(e=>{if(e.type===z){let t=e;return`${R(t.selectorText).map(L).join(`, `)} { ${t.style.cssText} }`}let t=e.cssRules;if(t){let n=e.cssText.indexOf(`{`);if(n===-1)return``;let r=B(t);return r?`${e.cssText.slice(0,n).trim()} { ${r} }`:``}return``}).filter(Boolean).join(`
`),V=/@import\b[^;]*;?/gi,H=e=>{try{let t=new CSSStyleSheet;return t.replaceSync(e),t.cssRules}catch{}let t=document.createElement(`style`);t.media=`not all`,t.textContent=e.replace(V,``),document.head.appendChild(t);try{return t.sheet?.cssRules??null}finally{t.remove()}},U=e=>{let t=H(e);return t?B(t):``},W=e=>{try{let t=new DOMParser().parseFromString(e,`text/html`),n=Array.from(t.querySelectorAll(`style`)).map(e=>{let t=e.textContent||``;return e.remove(),U(t)}).filter(Boolean);t.querySelectorAll(`link[rel="stylesheet" i]`).forEach(e=>e.remove());let r=t.createElement(`div`);r.className=P;let i=t.body,a=i.getAttribute(`style`);a&&r.setAttribute(`style`,a);let o=i.getAttribute(`bgcolor`);return o&&(r.style.backgroundColor=o),n.length&&(r.innerHTML=`<style>${s(n.join(`
`))}</style>`),r.innerHTML+=i.innerHTML,r.outerHTML}catch{return e}},G=`
  body { font: 13px/1.5 system-ui, -apple-system, 'Segoe UI', sans-serif; color: #171717; margin: 0; }
  h1 { font-size: 20px; font-weight: 600; margin: 0 0 16px; }
  .message { padding: 16px 0; border-top: 1px solid #e2e2e2; }
  .header { margin-bottom: 12px; break-inside: avoid; break-after: avoid; }
  .header div { color: #525252; }
  .header .from { color: #171717; font-weight: 600; }
  .header span { color: #7c7c7c; }
  .attachments { margin-top: 12px; color: #525252; }
  img { max-width: 100%; height: auto; }
  img[data-blocked-image] { display: none; }
  table { max-width: 100%; }
  pre, code { white-space: pre-wrap; }
  @page { margin: 16mm; }
`,K=(e,t)=>t?`<div><span>${c(e)}:</span> ${c(t)}</div>`:``,q=e=>`<div class="header">
          <div class="from">${c(e.from)}</div>
          ${K(__(`To`),e.to)}
          ${K(__(`Cc`),e.cc)}
          ${K(__(`Bcc`),e.bcc)}
          ${K(__(`Date`),d(e.receivedAt).format(`ddd, D MMM YYYY [at] h:mm A`))}
        </div>`,J=(e,t)=>{let n=c(e||__(`[No Subject]`)),r=t.map(e=>{let t=W(l(e.body,e.blockRemote)),n=e.attachments.length?`<div class="attachments">${c(__(`{0} attachments: {1}`,[String(e.attachments.length),e.attachments.join(`, `)]))}</div>`:``;return`<section class="message">
        ${q(e)}
        ${t}
        ${n}
      </section>`}).join(``);return`<!DOCTYPE html><html><head>${M(t.some(e=>e.blockRemote))}<meta charset="utf-8"><title>${n}</title>
    <style>${G}</style></head><body><h1>${n}</h1>${r}</body></html>`},Y=`
  .label { color: #7c7c7c; margin: -12px 0 16px; }
  .message { break-inside: avoid-page; }
  @media screen {
    html { background: #ffffff; }
    body { padding: 32px; }
  }
`,X=`
  :host { display: block; }
  img { max-width: 100%; height: auto; }
  img[data-blocked-image] { display: none; }
  table { max-width: 100%; }
  pre, code { white-space: pre-wrap; }
  * { position: static !important; }
`,Z=`allow-modals allow-same-origin allow-popups allow-popups-to-escape-sandbox`,Q=(e,t,n)=>{let r=c(e||__(`[No subject]`)),i=[r,c(t)].filter(Boolean).join(` · `),a=n.map(e=>{let{quoted_content:t,html_body:n}=o(e.body),r=t&&n||e.body,i=l(r,e.blockRemote);return`<article class="message">
        ${q(e)}
        <div class="body"><template><style>${X}</style><div>${i}</div></template></div>
        <div class="attachments">${K(__(`Attachments`),e.attachments.join(`, `))}</div>
      </article>`}).join(``);return`<!DOCTYPE html><html><head>${M(n.every(e=>e.blockRemote))}<meta charset="utf-8"><base target="_blank">
    <title>${i}</title><style>${G}${Y}</style></head>
    <body><h1>${r}</h1>${t?`<p class="label">${c(t)}</p>`:``}${a}</body></html>`},te=1e4,ne=50,re=async e=>{let t=[];e.querySelectorAll(`.body > template`).forEach(n=>{let r=n.parentElement.attachShadow({mode:`open`});r.append(e.importNode(n.content,!0)),n.remove(),t.push(...r.querySelectorAll(`img`))});let n=Date.now()+te;for(;t.some(e=>e.src&&!e.complete)&&Date.now()<n;)await new Promise(e=>setTimeout(e,ne))},$,ie=(e,t)=>{$?.remove();let n=document.createElement(`iframe`);$=n,n.setAttribute(`aria-hidden`,`true`),n.setAttribute(`sandbox`,`allow-modals allow-same-origin`),n.style.cssText=`position: fixed; right: 0; bottom: 0; width: 0; height: 0; border: 0;`,n.srcdoc=J(e,t),n.addEventListener(`load`,()=>{let e=n.contentWindow;if(!e)return n.remove();e.addEventListener(`afterprint`,()=>n.remove()),e.focus(),e.print()}),document.body.append(n)},ae=e=>{let{globalScreenedAddresses:n}=i(),r=t(()=>{let t=new Map;for(let e of n.data??[])t.set(e.email.toLowerCase(),e);for(let n of e.screenedAddresses.value.data??[])t.set(n.email.toLowerCase(),n);return[...t.values()]}),o=t=>!!e.identities.value.data?.some(e=>e.email===t)||r.value.some(e=>e.action===`Accepted`&&a(t,e.email));return{effectiveScreenedAddresses:r,blocksImagesFrom:t=>(e.account.value?.block_remote_images??!0)&&!o(t)}};export{ie as a,M as c,ee as d,m as f,g as h,re as i,N as l,k as m,Z as n,W as o,x as p,Q as r,A as s,ae as t,S as u};