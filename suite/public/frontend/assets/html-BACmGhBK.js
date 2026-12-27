var e=e=>e.replace(/[&<>"']/g,e=>({"&":`&amp;`,"<":`&lt;`,">":`&gt;`,'"':`&quot;`,"'":`&#39;`})[e]??e),t=e=>{let t=document.createElement(`template`);return t.innerHTML=e,t.content},n=(t,n)=>`
  <html>
    <head>
      <title>${e(t)}</title>
      <style>
        body { margin: 0; display: flex; justify-content: center; align-items: center; min-height: 100vh; }
        img { max-width: 100%; height: auto; }
        @media print { body { margin: 0; } img { max-width: 100%; height: auto; } }
      </style>
    </head>
    <body>
      <img src="${e(n)}" />
    </body>
  </html>
`,r=new Map([[`amp`,`&`],[`lt`,`<`],[`gt`,`>`],[`quot`,`"`],[`apos`,`'`],[`nbsp`,`\xA0`]]),i=/&(?:#(\d+)|#[xX]([\da-fA-F]+)|([a-zA-Z]+));/g,a=e=>e.replace(i,(e,t,n,i)=>{if(i)return r.get(i.toLowerCase())??e;let a=Number.parseInt(t??n,t?10:16);return a>=0&&a<=1114111?String.fromCodePoint(a):e}),o=/<([^<>\s]+@[^<>\s]+)>/g,s=e=>e.replace(o,`<b>&lt;$1&gt;</b>`),c=t=>e(t.replace(/\r\n?/g,`
`)).split(`
`).map(e=>e.replace(/^ +/,e=>`&nbsp;`.repeat(e.length))).join(`<br>`),l=e=>e?/<(html|head|body|div|p|span|table|td|tr|a|img|br|hr|h[1-6]|ul|ol|li|strong|em|b|i|font|style)[^>]*>/i.test(e):!1;export{n as a,l as i,s as n,t as o,e as r,c as s,a as t};