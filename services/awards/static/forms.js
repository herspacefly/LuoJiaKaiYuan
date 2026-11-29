const submit = document.querySelector("#award-submit");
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
