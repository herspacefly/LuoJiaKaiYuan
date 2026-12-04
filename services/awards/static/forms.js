const submit = document.querySelector("#award-submit");
const editionForm = document.querySelector("[data-awards-edition-form]");
if (editionForm) {
  const {unit, initial_reviewer: reviewer} = editionForm.elements;
  const status = editionForm.querySelector("#initial-reviewer-status");
  const publish = editionForm.querySelector("button[type='submit'], button:not([type])");
  const [placeholder, ...reviewers] = reviewer.options;

  function showUnitReviewers() {
    const selected = reviewer.value;
    const available = reviewers.filter(option => option.dataset.reviewUnit === unit.value);
    reviewer.replaceChildren(placeholder, ...available);
    reviewer.disabled = publish.disabled = !available.length;
    reviewer.value = available.some(option => option.value === selected)
      ? selected
      : available.find(option => option.value === editionForm.dataset.currentReviewer)?.value || "";
    status.textContent = !unit.value ? "请先选择所属单位。"
      : available.length ? "" : "该单位暂无审核人。请联系站点管理员设置审核资格。";
  }

  unit.addEventListener("change", showUnitReviewers);
  window.addEventListener("pageshow", showUnitReviewers);
  showUnitReviewers();
}

if (submit) {
  const search = document.querySelector("#award-search");
  const select = document.querySelector("#award-select");
  const displayName = submit.elements.display_name;
  const name = document.querySelector("#preview-name");
  const award = document.querySelector("#preview-award");

  function preview() {
    const option = select.selectedOptions[0];
    name.textContent = displayName.value;
    award.textContent = option?.value
      ? option.textContent + (option.dataset.audience === "public" ? " · 所有访客可见" : " · 仅登录用户")
      : "请先选择奖项";
    submit.elements.public.required = submit.elements.listed.checked && option?.dataset.audience === "public";
  }

  search.addEventListener("input", () => {
    const terms = search.value.toLocaleLowerCase().trim().split(/\s+/u);
    for (const option of select.options) {
      option.hidden = Boolean(option.value) && !terms.every(term => option.textContent.toLocaleLowerCase().includes(term));
    }
    if (select.selectedOptions[0]?.hidden) select.value = "";
    preview();
  });
  submit.addEventListener("input", preview);
  preview();
}
