const $=s=>document.querySelector(s)
for(const button of document.querySelectorAll('[data-modal]')){
 button.onclick=()=>$('#'+button.dataset.modal).showModal()
}
for(const close of document.querySelectorAll('.close'))close.onclick=()=>close.parentNode.close()
$('#copy').onclick=async()=>{
 const input=$('#links input')
 input.select()
 try{await navigator.clipboard.writeText(input.value);$('#copy').textContent='Đã sao chép'}
 catch{$('#copy').textContent='Chọn Sao chép trên thiết bị'}
}
const data=$('aside').dataset, initial=performance.now(), join=$('#join')
function update(){
 const now=+data.now+(performance.now()-initial)/1000
 const ended=now>=data.end,cancel=data.state==='cancel',open=now>=data.open,live=now>=data.start
 let seconds=Math.max(0,Math.ceil(data.start-now))
 const units=[86400,3600,60,1]
 document.querySelectorAll('.timer b').forEach((el,i)=>{
   el.textContent=String(Math.floor(seconds/units[i])).padStart(2,'0')
   seconds%=units[i]
 })
 $('.timer').hidden=live||cancel
 $('#notice').hidden=open||ended||cancel
 join.hidden=ended||cancel
 if(live||cancel){
   $('#caption').textContent=$('#status').textContent=cancel?'Đã hủy':ended?'Đã kết thúc':'Đang diễn ra'
 }
 if(open&&!ended&&!cancel&&data.preview==='0'&&data.state==='public'){
   join.href=join.dataset.link
   join.setAttribute('aria-disabled','false')
 }else join.removeAttribute('href')
 if(ended||cancel){
   document.querySelectorAll('[data-modal="signup"],[data-modal="dates"]').forEach(el=>el.hidden=true)
   return
 }
 setTimeout(update,500)
}
update()
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&performance.now()-initial>60000&&!$('dialog[open]'))location.reload()})
