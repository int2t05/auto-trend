// 全站交互：日报页大纲、已读标记、外链新窗口。
// 纯原生 JS，无依赖；每个功能块各自判断元素是否存在，互不影响。
(function () {
  'use strict';

  // ── 日报页大纲 ──
  var body = document.getElementById('report-body');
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
})();
