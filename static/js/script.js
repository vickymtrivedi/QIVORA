document.addEventListener("DOMContentLoaded", function () {

    const tokenElement = document.getElementById("token-data");

    if (!tokenElement) return;

    const tokenNumber = tokenElement.dataset.token;

    async function updateQueue() {
        try {
            const response = await fetch(`/queue-status/${encodeURIComponent(tokenNumber)}`);

            if (!response.ok) return;

            const data = await response.json();

            document.getElementById("queue-status").innerText = data.status;
            document.getElementById("people-ahead").innerText = data.people_ahead;
            document.getElementById("current-serving").innerText = data.current_serving;

            const message = document.getElementById("live-message");

            if (data.status === "Serving") {
                message.innerText = "It's your turn! Please proceed to the service counter.";
                message.style.background = "#dbeafe";
                message.style.color = "#1d4ed8";

            } else if (data.status === "Completed") {
                message.innerText = "Your service has been completed. Thank you!";
                message.style.background = "#dcfce7";
                message.style.color = "#15803d";

            } else if (data.status === "Cancelled") {
                message.innerText = "This booking has been cancelled. Please contact the service desk.";
                message.style.background = "#fee2e2";
                message.style.color = "#b91c1c";

            } else {
                message.innerText = "Please wait. Your token is in the queue.";
                message.style.background = "#eff6ff";
                message.style.color = "#1d4ed8";
            }

        } catch (error) {
            console.log("Queue update failed:", error);
        }
    }

    updateQueue();
    setInterval(updateQueue, 5000);

});