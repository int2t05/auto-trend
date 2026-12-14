// 全站交互：日报页阅读工具栏、项目折叠、大纲、已读标记、外链新窗口。
// 纯原生 JS，无依赖；每个功能块各自判断元素是否存在，互不影响。
(function () {
  'use strict';

  var body = document.getElementById('report-body');

  // ── 阅读设置 ──
  // 字号、行距、是否全部展开记在 localStorage（键 auto-trend-reading）；读不到或越界就用默认值。
  var READING_KEY = 'auto-trend-reading';
  var SIZE_DEFAULT = 16;
  var SIZE_MIN = 15;
  var SIZE_MAX = 21;
  var LEADINGS = [0.92, 1, 1.12];
  var reading = { size: SIZE_DEFAULT, leading: 1, expandAll: false };

  try {
    var saved = JSON.parse(localStorage.getItem(READING_KEY) || 'null');
    if (saved) {
      if (saved.size >= SIZE_MIN && saved.size <= SIZE_MAX) reading.size = Math.round(saved.size);
      if (LEADINGS.indexOf(saved.leading) !== -1) reading.leading = saved.leading;
      reading.expandAll = saved.expandAll === true;
    }
  } catch (e) {}

  function saveReading() {
    try {
      localStorage.setItem(READING_KEY, JSON.stringify(reading));
    } catch (e) {}
  }

  // ── 阅读工具栏 ──
  // 字号与行距通过两个 CSS 变量作用到正文，不改其他区域。无 JS 时工具栏保持 hidden，不留没有反应的按钮。
  var toolbar = document.getElementById('reading-toolbar');
  if (body && toolbar) {
    var smaller = document.getElementById('reading-smaller');
    var larger = document.getElementById('reading-larger');
    var sizeValue = document.getElementById('reading-size-value');
    var leadingButtons = Array.prototype.slice.call(toolbar.querySelectorAll('[data-leading]'));
    var reset = document.getElementById('reading-reset');

    var paintReading = function () {
      body.style.setProperty('--reading-scale', (reading.size / SIZE_DEFAULT).toFixed(3));
      body.style.setProperty('--reading-leading', String(reading.leading));
      sizeValue.textContent = reading.size;
      smaller.disabled = reading.size <= SIZE_MIN;
      larger.disabled = reading.size >= SIZE_MAX;
      leadingButtons.forEach(function (button) {
        button.setAttribute('aria-pressed', String(Number(button.getAttribute('data-leading')) === reading.leading));
      });
      reset.hidden = reading.size === SIZE_DEFAULT && reading.leading === 1;
    };

    var updateReading = function (change) {
      change();
      paintReading();
      saveReading();
    };

    smaller.addEventListener('click', function () {
      updateReading(function () { reading.size = Math.max(SIZE_MIN, reading.size - 1); });
    });
    larger.addEventListener('click', function () {
      updateReading(function () { reading.size = Math.min(SIZE_MAX, reading.size + 1); });
    });
    leadingButtons.forEach(function (button) {
      button.addEventListener('click', function () {
        updateReading(function () { reading.leading = Number(button.getAttribute('data-leading')); });
      });
    });
    reset.addEventListener('click', function () {
      updateReading(function () {
        reading.size = SIZE_DEFAULT;
        reading.leading = 1;
      });
    });

    paintReading();
    toolbar.hidden = false;
  }

  // ── 项目折叠 ──
  // 每个项目（h3）连同后面的内容收进一个 <details>：标题与星数行放进 <summary>，始终可见。
  // 没有 JS 时正文原样展开。默认折叠，记住「全部展开」的选择。
  var repos = [];
  if (body) {
    Array.prototype.forEach.call(body.querySelectorAll('h3'), function (heading) {
      var details = document.createElement('details');
      var summary = document.createElement('summary');
      details.className = 'repo';
      summary.className = 'repo-summary';

      // 标题后面紧跟的一段是语言与星数
      var meta = heading.nextElementSibling;
      heading.parentNode.insertBefore(details, heading);
      summary.appendChild(heading);
      if (meta && meta.tagName === 'P') {
        meta.className = 'repo-meta';
        summary.appendChild(meta);
      }
      details.appendChild(summary);

      // 其余内容收进折叠块，直到下一个项目、分隔线或小节标题
      var node = details.nextSibling;
      while (node && !(node.nodeType === 1 && /^(H2|H3|HR)$/.test(node.tagName))) {
        var next = node.nextSibling;
        details.appendChild(node);
        node = next;
      }
      repos.push(details);
    });
    if (repos.length) body.classList.add('is-foldable');
  }

  var toggleAll = document.getElementById('toggle-all-repos');
  var paintToggleAll = function () {
    if (!toggleAll) return;
    var allOpen = repos.every(function (repo) { return repo.open; });
    toggleAll.textContent = allOpen ? '全部折叠' : '全部展开';
  };

  if (repos.length) {
    repos.forEach(function (repo) {
      repo.open = reading.expandAll;
      repo.addEventListener('toggle', paintToggleAll);
    });
  } else if (toggleAll) {
    toggleAll.hidden = true;
  }
  paintToggleAll();

  if (toggleAll) {
    toggleAll.addEventListener('click', function () {
      reading.expandAll = !repos.every(function (repo) { return repo.open; });
      repos.forEach(function (repo) { repo.open = reading.expandAll; });
      // toggle 事件是异步的，这里直接刷新按钮文案
      paintToggleAll();
      saveReading();
    });
  }

  // ── 日报页大纲 ──
  var tocList = document.getElementById('toc-list');
  var toc = document.getElementById('toc');

  if (body && tocList) {
    var headings = Array.prototype.slice.call(body.querySelectorAll('h2, h3'));

    if (!headings.length) {
      if (toc) toc.hidden = true;
    } else {
      var links = headings.map(function (heading, index) {
        // 中文标题没有生成 id 时补一个，保证锚点可用
        if (!heading.id) heading.id = 'section-' + index;

        var item = document.createElement('li');
        var link = document.createElement('a');
        link.href = '#' + heading.id;
        link.textContent = heading.textContent;
        link.className = heading.tagName === 'H3' ? 'toc-h3' : 'toc-h2';
        link.addEventListener('click', function (event) {
          event.preventDefault();
          // 跳到某个项目时先把它展开
          var details = heading.closest('details.repo');
          if (details) details.open = true;
          heading.scrollIntoView({ behavior: 'smooth', block: 'start' });
          history.replaceState(null, '', '#' + heading.id);
        });
        item.appendChild(link);
        tocList.appendChild(item);
        return link;
      });

      // 高亮当前小节：取最后一个已滚过页首的标题
      var ticking = false;
      var updateActive = function () {
        ticking = false;
        var active = 0;
        for (var i = 0; i < headings.length; i++) {
          if (headings[i].getBoundingClientRect().top > 96) break;
          active = i;
        }
        links.forEach(function (link, i) {
          link.classList.toggle('is-active', i === active);
        });
      };

      window.addEventListener('scroll', function () {
        if (!ticking) {
          ticking = true;
          requestAnimationFrame(updateActive);
        }
      }, { passive: true });
      updateActive();
    }
  }

  // 宽屏大纲常驻；窄屏是正文顶部的折叠块，默认收起
  if (toc) {
    var narrow = window.matchMedia ? window.matchMedia('(max-width: 900px)') : null;
    var syncToc = function () {
      toc.open = !(narrow && narrow.matches);
    };
    syncToc();
    if (narrow) {
      if (narrow.addEventListener) narrow.addEventListener('change', syncToc);
      else if (narrow.addListener) narrow.addListener(syncToc);
    }
  }

  // 链接带项目锚点时，展开对应项目。放在大纲之后：标题的 id 由大纲补齐，这里才找得到。
  try {
    var hashed = document.getElementById(decodeURIComponent(location.hash.slice(1)));
    var owner = hashed && hashed.closest ? hashed.closest('details.repo') : null;
    if (owner) owner.open = true;
  } catch (e) {}

  // ── 已读标记 ──
  // read-state.js 是 localStorage 单一来源；这里只把状态画到页面上。
  function markReadDates() {
    if (!window.ReadState) return;
    var read = window.ReadState.load();
    document.querySelectorAll('[data-date]').forEach(function (el) {
      el.classList.toggle('is-read', read.has(el.getAttribute('data-date')));
    });
  }

  markReadDates();
  document.addEventListener('readstate:change', markReadDates);

  var readToggle = document.getElementById('read-toggle');
  // 日期取自 URL，不解析标题文本
  var dateMatch = location.pathname.match(/\/daily\/(\d{4}-\d{2}-\d{2})/);
  if (readToggle && dateMatch && window.ReadState) {
    var reportDate = dateMatch[1];

    var paintRead = function (isRead) {
      readToggle.textContent = isRead ? '已读' : '标记已读';
      readToggle.classList.toggle('is-read', isRead);
      readToggle.setAttribute('aria-pressed', String(isRead));
    };

    paintRead(window.ReadState.load().has(reportDate));
    readToggle.addEventListener('click', function () {
      paintRead(window.ReadState.toggle(reportDate));
      document.dispatchEvent(new Event('readstate:change'));
    });
  }

  // ── 外链 ──
  // 日报里的项目链接在新标签页打开，保留当前页
  if (body) {
    body.querySelectorAll('a[href^="http://"], a[href^="https://"]').forEach(function (link) {
      if (link.origin !== location.origin) {
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
      }
    });
  }

  // ── 左右栏拖拽调宽：双击恢复默认，宽度写入 localStorage ──
  (function setupRailResize() {
    var root = document.documentElement;
    function attach(rail, side, cssVar, storageKey, defaultWidth) {
      if (!rail) return;
      var MIN = 140;
      var MAX = 380;
      var clamp = function (v) { return Math.max(MIN, Math.min(MAX, Math.round(v))); };
      var apply = function (v) { root.style.setProperty(cssVar, clamp(v) + 'px'); };

      try {
        var saved = Number(localStorage.getItem(storageKey));
        if (saved >= MIN && saved <= MAX) apply(saved);
      } catch (e) {}

      var handle = document.createElement('div');
      handle.className = 'rail-resizer rail-resizer--' + side;
      handle.setAttribute('role', 'separator');
      handle.setAttribute('aria-orientation', 'vertical');
      handle.title = '拖动调整宽度，双击恢复默认';
      rail.appendChild(handle);

      handle.addEventListener('dblclick', function () {
        apply(defaultWidth);
        try { localStorage.removeItem(storageKey); } catch (e) {}
      });

      handle.addEventListener('pointerdown', function (e) {
        if (e.button !== 0) return;
        e.preventDefault();
        var startX = e.clientX;
        var startW = rail.getBoundingClientRect().width;
        handle.classList.add('is-dragging');
        document.body.classList.add('is-resizing-rail');
        handle.setPointerCapture(e.pointerId);

        var onMove = function (ev) {
          var dx = ev.clientX - startX;
          apply(side === 'left' ? startW + dx : startW - dx);
        };
        var onUp = function () {
          handle.classList.remove('is-dragging');
          document.body.classList.remove('is-resizing-rail');
          handle.removeEventListener('pointermove', onMove);
          handle.removeEventListener('pointerup', onUp);
          handle.removeEventListener('pointercancel', onUp);
          try {
            localStorage.setItem(storageKey, String(Math.round(rail.getBoundingClientRect().width)));
          } catch (err) {}
        };
        handle.addEventListener('pointermove', onMove);
        handle.addEventListener('pointerup', onUp);
        handle.addEventListener('pointercancel', onUp);
      });
    }

    attach(document.querySelector('.rail-left'), 'left', '--rail-left', 'at-rail-left', 196);
    attach(document.querySelector('.rail-right'), 'right', '--rail-right', 'at-rail-right', 196);
  })();
})();
