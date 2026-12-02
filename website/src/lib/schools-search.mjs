/**
 * Client-side & testable Chinese university search with common abbreviations
 * and ordered subsequence matching.
 */

export const SCHOOL_ALIASES = {
  "北航": ["北京航空航天大学"],
  "buaa": ["北京航空航天大学"],
  "清华": ["清华大学"],
  "thu": ["清华大学"],
  "北大": ["北京大学"],
  "pku": ["北京大学"],
  "人大": ["中国人民大学"],
  "北理": ["北京理工大学"],
  "北理工": ["北京理工大学"],
  "bit": ["北京理工大学"],
  "北邮": ["北京邮电大学"],
  "bupt": ["北京邮电大学"],
  "北师大": ["北京师范大学"],
  "bnu": ["北京师范大学"],
  "北科大": ["北京科技大学"],
  "ustb": ["北京科技大学"],
  "北化": ["北京化工大学"],
  "北工大": ["北京工业大学"],
  "华电": ["华北电力大学"],
  "中科大": ["中国科学技术大学"],
  "科大": ["中国科学技术大学"],
  "ustc": ["中国科学技术大学"],
  "合工大": ["合肥工业大学"],
  "哈工大": ["哈尔滨工业大学"],
  "hit": ["哈尔滨工业大学"],
  "哈工程": ["哈尔滨工程大学"],
  "复旦": ["复旦大学"],
  "fdu": ["复旦大学"],
  "上交": ["上海交通大学"],
  "交大": ["上海交通大学", "西安交通大学"],
  "sjtu": ["上海交通大学"],
  "同济": ["同济大学"],
  "华东师大": ["华东师范大学"],
  "浙大": ["浙江大学"],
  "zju": ["浙江大学"],
  "南大": ["南京大学"],
  "nju": ["南京大学"],
  "东大": ["东南大学"],
  "南航": ["南京航空航天大学"],
  "南理工": ["南京理工大学"],
  "苏大": ["苏州大学"],
  "武大": ["武汉大学"],
  "whu": ["武汉大学"],
  "华科": ["华中科技大学"],
  "华中大": ["华中科技大学"],
  "hust": ["华中科技大学"],
  "西交": ["西安交通大学"],
  "xjtu": ["西安交通大学"],
  "西工大": ["西北工业大学"],
  "nwpu": ["西北工业大学"],
  "西电": ["西安电子科技大学"],
  "川大": ["四川大学"],
  "成电": ["电子科技大学"],
  "中大": ["中山大学"],
  "华工": ["华南理工大学"],
  "天大": ["天津大学"],
  "南开": ["南开大学"],
  "吉大": ["吉林大学"],
  "大工": ["大连理工大学"],
  "东北大学": ["东北大学"],
  "厦大": ["厦门大学"],
  "山大": ["山东大学"],
  "海大": ["中国海洋大学"],
  "中南": ["中南大学"],
  "湖大": ["湖南大学"],
  "重大": ["重庆大学"],
  "兰大": ["兰州大学"],
  "国科大": ["中国科学院大学"],
};

export function isOrderedSubsequence(needle, haystack) {
  if (!needle) return true;
  let i = 0;
  for (let j = 0; j < haystack.length && i < needle.length; j += 1) {
    if (haystack[j] === needle[i]) i += 1;
  }
  return i === needle.length;
}

export function scoreSchoolMatch(school, rawQuery) {
  const q = String(rawQuery || "").trim().toLowerCase();
  if (!q) return 1;
  const name = String(school.name || "").toLowerCase();
  const province = String(school.province || "").toLowerCase();
  const type = String(school.type || "").toLowerCase();

  // 1. Exact alias match -> top priority
  const aliasTargets = SCHOOL_ALIASES[q];
  if (aliasTargets && aliasTargets.some((t) => name.includes(t.toLowerCase()))) {
    return 1000;
  }

  // 2. Exact name match
  if (name === q) return 950;
  // 3. Name starts with query
  if (name.startsWith(q)) return 850;
  // 4. Substring in name
  if (name.includes(q)) return 700 - name.indexOf(q);
  // 5. Partial alias key match (e.g., typing "北航" or "哈工")
  for (const [alias, targets] of Object.entries(SCHOOL_ALIASES)) {
    if (alias.startsWith(q) && targets.some((t) => name.includes(t.toLowerCase()))) {
      return 650;
    }
  }
  // 6. Province or type match
  if (province.includes(q)) return 400;
  if (type.includes(q)) return 350;
  // 7. Ordered subsequence match on name (e.g. "北航" -> "北京航空航天大学", "中科大" -> "中国科学技术大学")
  if (q.length >= 2 && isOrderedSubsequence(q, name)) {
    return 300 - Math.min(100, name.length);
  }
  return 0;
}

export function filterSchools(schools, { query = "", province = "", type = "" } = {}) {
  const pFilter = String(province || "").trim();
  const tFilter = String(type || "").trim().toLowerCase();
  const q = String(query || "").trim();

  const matched = [];
  for (const s of schools || []) {
    if (pFilter && s.province !== pFilter) continue;
    if (tFilter && String(s.type || "webvpn").toLowerCase() !== tFilter) continue;
    const score = scoreSchoolMatch(s, q);
    if (score > 0) {
      matched.push({ school: s, score });
    }
  }
  if (q) {
    matched.sort(
      (a, b) =>
        b.score - a.score ||
        a.school.name.length - b.school.name.length ||
        a.school.name.localeCompare(b.school.name, "zh-CN"),
    );
  }
  return matched.map((m) => m.school);
}
