// 首页日历：按月列出日报，区分已读 / 未读。
// 日期来自页面里注入的 window.__reportDates，已读状态来自 read-state.js（localStorage）。
(function () {
  'use strict';

  var grid = document.getElementById('cal-grid');
  var monthSelect = document.getElementById('cal-month');
  var prevButton = document.getElementById('cal-prev');
  var nextButton = document.getElementById('cal-next');
  var markAllButton = document.getElementById('mark-all-read');
  if (!grid || !monthSelect) return;

  function pad(n) {
    return (n < 10 ? '0' : '') + n;
  }

  function formatDate(d) {
    return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate());
  }

  function shiftMonth(key, offset) {
    var d = new Date(Number(key.slice(0, 4)), Number(key.slice(5, 7)) - 1 + offset, 1);
    return d.getFullYear() + '-' + pad(d.getMonth() + 1);
  }

  var dates = window.__reportDates || [];
  var reportSet = new Set(dates);
  var base = grid.getAttribute('data-base') || '';
  var today = formatDate(new Date());

  // 只列有日报的月份，从新到旧；默认停在最新一期所在月，而不是当月
  var months = Array.from(new Set(dates.map(function (date) {
    return date.slice(0, 7);
  }))).sort().reverse();
  if (!months.length) months = [today.slice(0, 7)];

  var newest = months[0];
  var oldest = months[months.length - 1];
  var current = newest;

  months.forEach(function (key) {
    var option = document.createElement('option');
    option.value = key;
    option.textContent = key.slice(0, 4) + ' 年 ' + Number(key.slice(5, 7)) + ' 月';
    monthSelect.appendChild(option);
  });

  function render() {
    var read = window.ReadState ? window.ReadState.load() : new Set();
    var year = Number(current.slice(0, 4));
    var month = Number(current.slice(5, 7)) - 1;

    monthSelect.value = current;
    prevButton.disabled = current <= oldest;
    nextButton.disabled = current >= newest;
    grid.textContent = '';

    // 周一作一周第一天
    var leading = (new Date(year, month, 1).getDay() + 6) % 7;
    var days = new Date(year, month + 1, 0).getDate();

    for (var i = 0; i < leading; i++) {
      var blank = document.createElement('span');
      blank.className = 'cal-day is-empty';
      grid.appendChild(blank);
    }

    for (var day = 1; day <= days; day++) {
      var date = year + '-' + pad(month + 1) + '-' + pad(day);
      var cell;

      if (reportSet.has(date)) {
        var isRead = read.has(date);
        cell = document.createElement('a');
        cell.href = base + date + '.html';
        cell.className = 'cal-day has-report' + (isRead ? ' is-read' : '');
        cell.setAttribute('data-date', date);
        cell.setAttribute('aria-label', date + ' 日报（' + (isRead ? '已读' : '未读') + '）');
      } else {
        cell = document.createElement('span');
        cell.className = 'cal-day';
      }

      cell.textContent = day;
      if (date === today) cell.classList.add('is-today');
      grid.appendChild(cell);
    }
  }

  monthSelect.addEventListener('change', function () {
    current = monthSelect.value;
    render();
  });

  prevButton.addEventListener('click', function () {
    current = shiftMonth(current, -1);
    render();
  });

  nextButton.addEventListener('click', function () {
    current = shiftMonth(current, 1);
    render();
  });

  // 全部标为已读：所有日报日期全量写入已读集
  markAllButton.addEventListener('click', function () {
    if (!window.ReadState) return;
    if (!window.confirm('将全部 ' + reportSet.size + ' 期日报标为已读？')) return;

    var read = window.ReadState.load();
    reportSet.forEach(function (date) {
      read.add(date);
    });
    window.ReadState.save(read);
    render();
    document.dispatchEvent(new Event('readstate:change'));
  });

  document.addEventListener('readstate:change', render);
  render();
})();
