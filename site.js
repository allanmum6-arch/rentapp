(function(){
// solar calculator: 4.5 hours of good sun, a quarter lost on the way; the battery carries 60% of a day and is not run flat
var c=document.querySelector('.calc');
if(c){var W=(+c.dataset.watts||450)/1000,q=function(k){return c.querySelector('[data-c='+k+']')};
  var sum=function(){var u=0;c.querySelectorAll('input:checked').forEach(function(x){u+=+x.value||0});
    q('u').textContent=u?u.toFixed(1)+' units':'0';q('p').textContent=Math.ceil(u/(4.5*.75)/W-1e-9);q('b').textContent=u?(Math.ceil(u*.6/.85/.5-1e-9)*.5).toFixed(1)+' kWh':'0'};
  c.addEventListener('change',sum);sum()}
// one tap sends one enquiry
document.querySelectorAll('form.ask').forEach(function(f){var sent=0;f.addEventListener('submit',function(e){if(sent)e.preventDefault();sent=1;setTimeout(function(){sent=0},8000)})});
addEventListener('pageshow',function(e){if(e.persisted)document.querySelectorAll('form.ask').forEach(function(f){f.reset()})});
})();
