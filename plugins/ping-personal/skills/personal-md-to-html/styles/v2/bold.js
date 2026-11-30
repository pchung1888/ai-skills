// Buttons for the bold v2 figures (style 4). Every picture is complete without this script.
(function () {
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  document.documentElement.classList.add('vv-js');
  function each(sel, root, fn) { Array.prototype.forEach.call(root.querySelectorAll(sel), fn); }

  // Sankey fork: one button per branch. The pressed branch is the live path and takes the wide band.
  each('figure[data-bold="sankey"]', document, function (fig) {
    each('button[data-k]', fig, function (btn) {
      btn.addEventListener('click', function () {
        var k = btn.getAttribute('data-k');
        each('button[data-k]', fig, function (b) { b.setAttribute('aria-pressed', String(b === btn)); });
        each('.br', fig, function (g) {
          var on = g.getAttribute('data-k') === k;
          g.classList.toggle('live', on);
          g.classList.toggle('focal', on);
        });
      });
    });
  });

  // Isometric staircase climber: Previous and Next move the marker one step.
  each('figure[data-bold="climber"]', document, function (fig) {
    var man = fig.querySelector('.climber'), out = fig.querySelector('output');
    var count = fig.querySelectorAll('.stp[data-k]').length;
    var cur = +fig.getAttribute('data-cur');
    function show(k) {
      cur = Math.max(1, Math.min(count, k));
      each('.stp[data-k]', fig, function (g) {
        var i = +g.getAttribute('data-k');
        g.classList.toggle('done', i < cur);
        g.classList.toggle('focal', i === cur);
        if (i === cur) man.style.transform = 'translate(' + g.getAttribute('data-x') + 'px,' + g.getAttribute('data-y') + 'px)';
      });
      each('.vv-panel li', fig, function (li, i) {
        if (i + 1 === cur) li.setAttribute('aria-current', 'step'); else li.removeAttribute('aria-current');
      });
      out.textContent = 'Step ' + cur + ' of ' + count;
    }
    each('button[data-go]', fig, function (btn) {
      btn.addEventListener('click', function () { show(cur + (+btn.getAttribute('data-go'))); });
    });
  });

  // Swimlane played as a run: a token walks the steps. A loop run goes back once and repeats steps.
  each('figure[data-bold="run"]', document, function (fig) {
    var svg = fig.querySelector('svg'), tok = fig.querySelector('.tk'), out = fig.querySelector('output');
    var pts = JSON.parse(svg.getAttribute('data-pts')), loops = JSON.parse(svg.getAttribute('data-loops'));
    var seq = [], pos = 0, timer = null;
    function again(upto) {  // how many of the first `upto` steps were already run before
      var seen = {}, n = 0, i;
      for (i = 0; i < upto; i++) { if (seen[seq[i]]) n++; seen[seq[i]] = 1; }
      return n;
    }
    function place() {
      var p = pts[seq[pos] - 1];
      tok.style.transform = 'translate(' + p[0] + 'px,' + p[1] + 'px)';
      tok.classList.add('on');
      out.textContent = String(again(pos + 1));
    }
    function stop() { clearInterval(timer); timer = null; }
    function play() {
      if (timer) return;
      if (pos >= seq.length - 1) pos = 0;
      if (reduce) { pos = seq.length - 1; place(); return; }  // no walking: show the end and the count
      place();
      timer = setInterval(function () {
        if (pos >= seq.length - 1) { stop(); return; }
        pos++;
        place();
      }, 520);
    }
    function choose(r) {
      var i;
      stop();
      seq = [];
      if (r < 0) { for (i = 1; i <= pts.length; i++) seq.push(i); }
      else {
        for (i = 1; i <= loops[r][0]; i++) seq.push(i);
        for (i = loops[r][1]; i <= pts.length; i++) seq.push(i);
      }
      pos = 0;
      each('.lp', fig, function (g) { g.classList.toggle('focal', +g.getAttribute('data-k') === r); });
      each('button[data-run]', fig, function (b) { b.setAttribute('aria-pressed', String(+b.getAttribute('data-run') === r)); });
      tok.classList.remove('on');
      out.textContent = '0';
    }
    each('button[data-run]', fig, function (btn) {
      btn.addEventListener('click', function () { choose(+btn.getAttribute('data-run')); play(); });
    });
    fig.querySelector('[data-act="play"]').addEventListener('click', play);
    fig.querySelector('[data-act="pause"]').addEventListener('click', stop);
    choose(-1);
  });
})();
