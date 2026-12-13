(() => {
  const MAX_BYTES = Math.floor(3.5 * 1024 * 1024);
  const COMPRESSION_STEPS = [
    [1280, 0.82],
    [1280, 0.65],
    [960, 0.65],
    [800, 0.5],
  ];

  const form = document.getElementById("report-form");
  const seenAt = document.getElementById("id_seen_at");
  const locateBtn = document.getElementById("locate");
  const locInput = document.getElementById("id_location");
  const locStatus = document.getElementById("locStatus");
  const imageInput = document.getElementById("id_image");
  const preview = document.getElementById("preview");
  const imageStatus = document.getElementById("imageStatus");
  const submitBtn = document.getElementById("submit-btn");

  let previewObjectUrl = null;

  if (seenAt) {
    const now = new Date();
    const today = new Date(now - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    seenAt.max = today;
    if (!seenAt.value) {
      seenAt.value = today;
    }
  }

  if (locateBtn && locInput && locStatus) {
    locateBtn.addEventListener("click", () => {
      const fail = () => {
        locStatus.textContent = "Couldn't get your location. Type a landmark instead.";
      };
      if (!navigator.geolocation) {
        fail();
        return;
      }
      locStatus.textContent = "Finding you…";
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          locInput.value = `${pos.coords.latitude.toFixed(5)}, ${pos.coords.longitude.toFixed(5)}`;
          locStatus.textContent = "Location added.";
        },
        fail,
        { enableHighAccuracy: true, timeout: 10000 }
      );
    });
  }

  async function compressImage(file) {
    const bmp = await createImageBitmap(file);
    try {
      let bestBlob = null;
      for (const [maxDim, quality] of COMPRESSION_STEPS) {
        const scale = Math.min(1, maxDim / Math.max(bmp.width, bmp.height));
        const canvas = document.createElement("canvas");
        canvas.width = Math.max(1, Math.round(bmp.width * scale));
        canvas.height = Math.max(1, Math.round(bmp.height * scale));
        canvas.getContext("2d").drawImage(bmp, 0, 0, canvas.width, canvas.height);
        const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", quality));
        if (!blob) continue;
        bestBlob = blob;
        if (blob.size <= MAX_BYTES) {
          break;
        }
      }
      return bestBlob;
    } finally {
      bmp.close();
    }
  }

  function clearPreview() {
    if (previewObjectUrl) {
      URL.revokeObjectURL(previewObjectUrl);
      previewObjectUrl = null;
    }
    if (preview) {
      preview.removeAttribute("src");
      preview.style.display = "none";
    }
  }

  function setImageStatus(text, isError) {
    if (!imageStatus) return;
    imageStatus.textContent = text;
    imageStatus.classList.toggle("is-error", Boolean(isError));
  }

  if (imageInput) {
    imageInput.addEventListener("change", async (e) => {
      const input = e.target;
      let file = input.files && input.files[0];
      clearPreview();
      setImageStatus("", false);
      if (!file) return;

      if (submitBtn) submitBtn.disabled = true;
      setImageStatus("Optimising photo…", false);

      try {
        const compressed = await compressImage(file);
        if (compressed && (compressed.size < file.size || file.size > MAX_BYTES)) {
          file = new File([compressed], "photo.jpg", { type: "image/jpeg" });
          const dt = new DataTransfer();
          dt.items.add(file);
          input.files = dt.files;
        }
      } catch (_err) {
        // Keep the original file if browser decoding is unavailable; size check still applies below.
      }

      if (file.size > MAX_BYTES) {
        input.value = "";
        setImageStatus(
          "Photo is over 3.5 MB even after compression. Please choose a smaller photo.",
          true
        );
        if (submitBtn) submitBtn.disabled = false;
        return;
      }

      if (preview) {
        previewObjectUrl = URL.createObjectURL(file);
        preview.src = previewObjectUrl;
        preview.style.display = "block";
      }
      setImageStatus(`Ready (${(file.size / 1024).toFixed(0)} KB).`, false);
      if (submitBtn) submitBtn.disabled = false;
    });
  }

  if (form && submitBtn) {
    form.addEventListener("submit", () => {
      if (form.checkValidity()) {
        submitBtn.disabled = true;
      }
    });
  }
})();
