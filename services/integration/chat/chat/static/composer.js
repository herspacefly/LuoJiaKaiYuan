(() => {
  "use strict";

  const id = (name) => document.getElementById(name);
  const message = id("message");
  const petImage = id("desktop-personal-pet");
  const petHost = id("cc-mascot");
  const plan = id("cc-plan");
  const compactBanner = id("cc-compaction-banner");
  const disclosures = Array.from(document.querySelectorAll(".cc-disclosure"));
  const previews = new WeakMap();
  let player;
  let petChoice = "off";
  let activeConversation = null;
  let compaction = null;
  let compactionVersion = 0;

  function mountPet() {
    const personal = !petImage.hidden && petImage.hasAttribute("src");
    id("cc-pet").hidden = !personal && petChoice === "off";
    if (personal || petChoice === "off") {
      player?.destroy();
      player = null;
    } else if (player) {
      player.setPet(petChoice);
    } else {
      player = window.LuoJiaMascot?.create(petHost, { pet: petChoice });
    }
    id("pet-choice").value = petChoice;
  }

  function pet(name) {
    player?.setState(name);
  }

  async function save(patch) {
    const account = user;
    try {
      await request("/composer", { method: "PUT", body: patch });
    } catch (error) {
      if (user === account) {
        feedback("notice", errorText(error, "此偏好暂时无法保存，当前页面仍可使用。"), true);
      }
    }
  }

  async function load(account) {
    try {
      const data = await request("/composer");
      if (account !== user) return;
      setAgentMode(data.settings.permission);
      plan.checked = data.settings.plan === true;
      petChoice = ["off", "crab", "deepy", "whalegirl"].includes(data.settings.pet) ? data.settings.pet : "off";
      mountPet();
      updateControls();
    } catch {
      // The workbench still works with the read-only defaults.
    }
  }

  function renderCompaction() {
    compactBanner.hidden = !compaction;
    id("cc-compact-text").textContent = compaction ? `已整理较早的 ${compaction.turn_count} 轮对话` : "";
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
    if (!activeConversation || control.disabled) return;
    const selected = activeConversation;
    const account = user;
    const version = ++compactionVersion;
    control.disabled = true;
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
      control.disabled = false;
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
  document.addEventListener("click", (event) => {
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
    setAgentMode(id("agent-mode").value);
    void save({ plan: plan.checked });
  });
  id("pet-choice").addEventListener("change", (event) => {
    petChoice = event.currentTarget.value;
    mountPet();
    void save({ pet: petChoice });
  });
  new MutationObserver(mountPet).observe(petImage, { attributes: true, attributeFilter: ["src", "hidden"] });

  window.composerUI = {
    get plan() { return plan.checked; },
    get compaction() { return compaction; },
    closeDisclosures,
    resize,
    pet,
    load,
    save,
    conversationChanged,
    changeCompaction,
    previewFor,
    reset() {
      plan.checked = false;
      petChoice = "off";
      mountPet();
      closeDisclosures();
      void conversationChanged(null);
    },
  };
})();
