// click để copy acc/pass
document.querySelectorAll('.copy').forEach(el=>{
  el.style.cursor='pointer';
  el.title='Bấm để copy';
  el.addEventListener('click',()=>{
    navigator.clipboard?.writeText(el.textContent.trim()).then(()=>{
      const old=el.textContent;
      el.textContent='✔ Đã copy';
      setTimeout(()=>el.textContent=old,900);
    });
  });
});
