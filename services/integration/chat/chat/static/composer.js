(() => {
  "use strict";

  const id = (name) => document.getElementById(name);
  const message = id("message");
  const petHosts = [...document.querySelectorAll(".cc-mascot[data-pet]")];
  const effort = id("cc-effort");
  const efforts = ["minimal", "low", "medium", "high", "maximal"];
  const effortLabels = ["最低", "低", "中", "高", "最高"];
  const plan = id("cc-plan");
  const quickPlan = id("cc-quick-plan");
  const quickCompact = id("cc-quick-compact");
  const compactNote = id("cc-quick-compact-note");
  const compactBanner = id("cc-compaction-banner");
  const disclosures = Array.from(document.querySelectorAll(".cc-disclosure"));
  const previews = new WeakMap();
  const petImage = id("desktop-personal-pet");
  const petStage = id("cc-pet");
  const petSelector = id("pet-choice");
  const petChoices = [...petSelector.querySelectorAll("input")];
  let petChoice = "crab";
  let player;
  let mountedHost;
  let activeConversation = null;
  let compaction = null;
  let compactionVersion = 0;
  let changingCompaction = false;
  let preferenceUpdate = Promise.resolve();

  function mountPet() {
    const custom = !petImage.hidden && petImage.hasAttribute("src");
    const selected = custom ? null : petHosts.find((host) => host.dataset.pet === petChoice);
    for (const host of petHosts) host.hidden = host !== selected;
    petStage.hidden = !custom && !selected;
    if (selected) petStage.dataset.builtIn = petChoice;
    else delete petStage.dataset.builtIn;
    if (selected !== mountedHost) {
      player?.destroy();
      player = selected ? window.LuoJiaMascot?.create(selected, { pet: petChoice }) : null;
      mountedHost = selected;
    }
    for (const choice of petChoices) choice.checked = choice.value === petChoice;
  }

  function pet(name) {
    player?.setState(name);
  }

  function renderEffort() {
    const label = effortLabels[Number(effort.value)];
    id("cc-effort-label").textContent = label;
    effort.setAttribute("aria-valuetext", label);
  }

  function save(patch) {
    const account = user;
    preferenceUpdate = preferenceUpdate.then(async () => {
      if (!account || user !== account) return;
      try {
        await request("/composer", { method: "PUT", body: patch });
      } catch (error) {
        if (user === account) {
          feedback("notice", errorText(error, "此偏好暂时无法保存，当前页面仍可使用。"), true);
        }
      }
    });
    return preferenceUpdate;
  }

  async function load(account) {
    mountPet();
    try {
      const data = await request("/composer");
      if (account !== user) return;
      plan.checked = data.settings.plan === true;
      setAgentMode(data.settings.permission);
      if (petChoices.some((choice) => choice.value === data.settings.pet)) {
        petChoice = data.settings.pet;
        mountPet();
      }
      effort.value = efforts.includes(data.settings.effort) ? efforts.indexOf(data.settings.effort) : 3;
      renderEffort();
      updateControls();
    } catch {
      // The workbench still works with the read-only defaults.
    }
  }

  function renderCompaction() {
    compactBanner.hidden = !compaction;
    id("cc-compact-text").textContent = compaction ? `已整理较早的 ${compaction.turn_count} 轮对话` : "";
  }

  function canCompact() {
    return Boolean(activeConversation) && !message.readOnly && !changingCompaction &&
      thread.childElementCount >= 5 && thread.lastElementChild?.dataset.status !== "processing";
  }

  function updateQuickActions() {
    quickPlan.disabled = message.readOnly;
    quickCompact.disabled = !canCompact();
    compactNote.hidden = thread.childElementCount >= 5;
  }

  async function conversationChanged(next) {
    if (next === activeConversation) return;
    activeConversation = next;
    compaction = null;
    renderCompaction();
    const version = ++compactionVersion;
    if (!next) return;
    try {
      const data = await request(conversationPath(next) + "/stats");
      if (version !== compactionVersion) return;
      compaction = data.compaction;
      renderCompaction();
    } catch {
      // Context statistics are optional when reopening a conversation.
    }
  }

  async function changeCompaction(method, control) {
    if (!activeConversation || control.disabled || changingCompaction || message.readOnly) return;
    const selected = activeConversation;
    const account = user;
    const version = ++compactionVersion;
    changingCompaction = true;
    control.disabled = true;
    updateQuickActions();
    try {
      const data = await request(conversationPath(selected) + "/compaction", { method });
      if (version !== compactionVersion) return;
      compaction = data?.compaction ?? null;
      renderCompaction();
      feedback("notice", method === "POST" ? "已整理较早的对话，后续消息会带上摘要。" : "已取消压缩。");
      if (method === "POST") pet("compacting");
      if (viewPane === "context") id("tab-context").focus();
      updateControls();
    } catch (error) {
      if (user === account && selected === activeConversation) {
        const text = method === "POST" ? "压缩失败，请稍后再试。" : "取消压缩失败，请重试。";
        feedback("notice", errorText(error, text), true);
      }
    } finally {
      changingCompaction = false;
      control.disabled = false;
      updateQuickActions();
    }
  }

  function previewFor(file) {
    if (file.id || !/^image\/(png|jpeg|gif|webp)$/u.test(file.type)) return null;
    if (!previews.has(file)) {
      const reader = new FileReader();
      previews.set(file, null);
      reader.addEventListener("load", () => {
        previews.set(file, reader.result);
        window.chatAttachments.redraw(file);
      });
      reader.readAsDataURL(file);
    }
    return previews.get(file);
  }

  function closeDisclosures() {
    for (const disclosure of disclosures) disclosure.open = false;
  }

  for (const disclosure of disclosures) {
    disclosure.addEventListener("toggle", () => {
      if (!disclosure.open) return;
      for (const other of disclosures) if (other !== disclosure) other.open = false;
    });
  }
  document.addEventListener("pointerdown", (event) => {
    for (const disclosure of disclosures) if (!disclosure.contains(event.target)) disclosure.open = false;
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || event.defaultPrevented) return;
    const open = disclosures.find((disclosure) => disclosure.open);
    if (open) {
      open.open = false;
      open.querySelector("summary").focus();
      event.preventDefault();
    }
  });

  message.addEventListener("paste", (event) => {
    if (message.readOnly) return;
    const files = Array.from(event.clipboardData?.files ?? []);
    if (!files.length) return;
    event.preventDefault();
    addFiles(files);
  });

  function resize() {
    message.style.height = "auto";
    message.style.height = message.scrollHeight + "px";
  }

  message.addEventListener("input", resize);
  plan.addEventListener("change", () => {
    setAgentMode(agentMode.value);
    void save({ plan: plan.checked });
  });
  quickPlan.addEventListener("click", () => {
    closeDisclosures();
    plan.click();
    plan.focus();
  });
  quickCompact.addEventListener("click", async () => {
    closeDisclosures();
    id("composer-add-toggle").focus();
    await changeCompaction("POST", quickCompact);
  });
  effort.addEventListener("input", renderEffort);
  effort.addEventListener("change", () => void save({ effort: efforts[Number(effort.value)] }));
  petSelector.addEventListener("change", (event) => {
    petChoice = event.target.value;
    if (!petImage.hidden) {
      try { localStorage.removeItem(storageKey() + ":pet"); } catch { /* Current selection still applies. */ }
      renderPersonalPet(null);
    }
    mountPet();
    void save({ pet: petChoice });
  });
  new MutationObserver(mountPet).observe(petImage, { attributes: true, attributeFilter: ["src", "hidden"] });
  renderEffort();

  window.composerUI = {
    get effort() { return efforts[Number(effort.value)]; },
    get plan() { return plan.checked; },
    get compaction() { return compaction; },
    closeDisclosures,
    canCompact,
    updateQuickActions,
    resize,
    pet,
    load,
    save,
    conversationChanged,
    changeCompaction,
    previewFor,
    reset() {
      plan.checked = false;
      effort.value = "3";
      renderEffort();
      petChoice = "crab";
      player?.destroy();
      player = null;
      mountedHost = undefined;
      closeDisclosures();
      void conversationChanged(null);
    },
  };
})();
