// Saves the reader's question for one idea. Rendered pages carry no ask box; the review artifact
// (docs/visual-variety/round2/build_artifact.py) adds one per idea and defines
// window.vvSaveAsk(idea, text, form), which may return a promise. With no host the question stays in localStorage.
(function () {
  function ready(form) {
    var box = form.querySelector('textarea');
    var status = form.querySelector('.vv-ask-status');
    function say(msg) { status.textContent = msg; }
    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var idea = form.getAttribute('data-idea');
      var text = box.value.replace(/^\s+|\s+$/g, '');
      if (!text) { say('Type a question first.'); return; }
      function done() { box.value = ''; say('Saved. Thank you.'); }
      function fail() { say('Could not save the question.'); }
      try {
        if (typeof window.vvSaveAsk === 'function') {
          Promise.resolve(window.vvSaveAsk(idea, text, form)).then(done, fail);
          return;
        }
        var key = 'vv-ask:' + location.pathname;
        var all = JSON.parse(localStorage.getItem(key) || '{}');
        (all[idea] = all[idea] || []).push(text);
        localStorage.setItem(key, JSON.stringify(all));
        box.value = ''; say('Saved in this browser only.');
      } catch (err) { fail(); }
    });
  }
  Array.prototype.forEach.call(document.querySelectorAll('form.vv-ask'), ready);
})();
