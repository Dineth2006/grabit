const args = new URLSearchParams(location.hash.slice(1));
for (const key of ["name", "version", "folder", "address"]) {
  const field = document.getElementById(key);
  if (field.readOnly) field.value = args.get(key);
  else field.textContent = args.get(key);
}
for (const button of document.querySelectorAll("button")) {
  const label = button.textContent;
  button.onclick = async () => {
    const field = button.previousElementSibling;
    field.select();
    try {
      await navigator.clipboard.writeText(field.value);
      button.textContent = "Copied";
    } catch {
      button.textContent = "Press Ctrl+C";
    }
    setTimeout(() => { button.textContent = label; }, 1800);
  };
}
