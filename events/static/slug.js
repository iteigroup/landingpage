document.addEventListener('DOMContentLoaded',()=>{
 const title=document.querySelector('#id_title'),slug=document.querySelector('#id_slug')
 if(!title||!slug)return
 const initial=slug.value, hint=document.createElement('small')
 slug.after(hint)
 let manual=!!initial,timer,seq=0
 function check(el){
   const id=++seq
   clearTimeout(timer)
   timer=setTimeout(async()=>{
     const result=await fetch('/admin/events/event/slug/?v='+encodeURIComponent(el.value))
     if(!result.ok||id!==seq)return
     const {value,taken}=await result.json()
     if(el===title)slug.value=value
     hint.textContent=' mt.eigroup.io/'+value+(taken&&value!==initial?' · Đã sử dụng':'')
   },250)
 }
 title.oninput=()=>{if(!manual)check(title)}
 slug.oninput=()=>{manual=true;check(slug)}
})
