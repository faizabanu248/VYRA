const mediaUrl = document.getElementById("mediaUrl");
const infoBtn = document.getElementById("infoBtn");
const pasteBtn = document.getElementById("pasteBtn");

const message = document.getElementById("message");
const mediaResult = document.getElementById("mediaResult");

const progressContainer = document.getElementById("downloadProgress");
const progressBar = document.getElementById("progressBar");
const progressText = document.getElementById("progressText");
const progressPercent = document.getElementById("progressPercent");

const downloadLink = document.getElementById("downloadLink");

let currentUrl = "";
let pollingTimer = null;


function showMessage(text) {
    message.textContent = text;
    message.style.display = "block";
}


function formatDuration(seconds) {
    if (!seconds) return "Unknown";

    const minutes = Math.floor(seconds / 60);
    const remaining = seconds % 60;

    return `${minutes}:${String(remaining).padStart(2, "0")}`;
}


pasteBtn.addEventListener("click", async () => {
    try {
        mediaUrl.value = await navigator.clipboard.readText();
        showMessage("Link pasted successfully.");
    } catch {
        showMessage("Please paste your link manually.");
    }
});


function displayMedia(media) {

    mediaResult.replaceChildren();

    const card = document.createElement("div");
    card.className = "media-preview";

    const thumbnail = document.createElement("img");
    thumbnail.className = "media-thumbnail";
    thumbnail.alt = "Media thumbnail";

    if (media.thumbnail) {
        thumbnail.src = media.thumbnail;
    }

    const details = document.createElement("div");
    details.className = "media-details";

    const title = document.createElement("h3");
    title.textContent = media.title || "Unknown title";

    const uploader = document.createElement("p");
    uploader.textContent = `Uploader: ${media.uploader || "Unknown"}`;

    const duration = document.createElement("p");
    duration.textContent = `Duration: ${formatDuration(media.duration)}`;

    const heading = document.createElement("h4");
    heading.textContent = "Select video quality";

    const selector = document.createElement("select");
    selector.className = "format-select";
    selector.id = "formatSelect";

    const defaultOption = document.createElement("option");
    defaultOption.value = "";
    defaultOption.textContent = "Choose quality";

    selector.appendChild(defaultOption);

    (media.formats || []).forEach(format => {

        const option = document.createElement("option");

        option.value = format.format_id;

        option.textContent =
            `${format.resolution || "Unknown"} | ${format.ext || "Unknown"}`;

        selector.appendChild(option);
    });

    const downloadButton = document.createElement("button");

    downloadButton.className = "primary-btn";
    downloadButton.textContent = "Download Selected Quality ↓";

    downloadButton.addEventListener("click", startDownload);

    details.append(
        title,
        uploader,
        duration,
        heading,
        selector,
        downloadButton
    );

    card.append(thumbnail, details);

    mediaResult.appendChild(card);
}


infoBtn.addEventListener("click", async () => {

    const url = mediaUrl.value.trim();

    if (!url) {
        showMessage("Please enter a media URL.");
        return;
    }

    if (!/^https?:\/\//i.test(url)) {
        showMessage("Please enter a valid HTTP or HTTPS URL.");
        return;
    }

    currentUrl = url;

    infoBtn.disabled = true;
    infoBtn.textContent = "Processing...";

    mediaResult.replaceChildren();
    downloadLink.hidden = true;
    progressContainer.hidden = true;

    showMessage("Retrieving media information...");

    try {

        const response = await fetch("/api/info", {
            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({ url })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Unable to retrieve media.");
        }

        displayMedia(data.media);

        showMessage("Media information retrieved successfully!");

    } catch (error) {

        showMessage(error.message);

    } finally {

        infoBtn.disabled = false;
        infoBtn.textContent = "Get Media Information →";
    }
});


async function startDownload() {

    const selector = document.getElementById("formatSelect");

    const formatId = selector.value;

    if (!formatId) {
        showMessage("Please select a video quality.");
        return;
    }

    downloadLink.hidden = true;

    progressContainer.hidden = false;

    progressBar.style.width = "0%";
    progressPercent.textContent = "0%";
    progressText.textContent = "Starting download...";

    showMessage("Your download is being prepared.");

    try {

        const response = await fetch("/api/download", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                url: currentUrl,
                format_id: formatId
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Could not start download.");
        }

        checkDownloadStatus(data.job_id);

    } catch (error) {

        showMessage(error.message);
        progressContainer.hidden = true;
    }
}


async function checkDownloadStatus(jobId) {

    try {

        const response = await fetch(`/api/status/${jobId}`);

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Unable to check download.");
        }

        const progress = data.progress || 0;

        progressBar.style.width = `${progress}%`;
        progressPercent.textContent = `${progress}%`;

        progressText.textContent =
            data.status === "processing"
                ? "Preparing your file..."
                : "Downloading...";

        if (data.status === "completed") {

            clearTimeout(pollingTimer);

            progressBar.style.width = "100%";
            progressPercent.textContent = "100%";
            progressText.textContent = "Download completed!";

            downloadLink.href = data.download_url;
            downloadLink.hidden = false;

            showMessage("Your file is ready. Click below to save it.");

            return;
        }

        if (data.status === "error") {
            throw new Error(data.error || "Download failed.");
        }

        pollingTimer = setTimeout(
            () => checkDownloadStatus(jobId),
            1000
        );

    } catch (error) {

        clearTimeout(pollingTimer);

        showMessage(error.message);
        progressText.textContent = "Download failed.";
    }
}