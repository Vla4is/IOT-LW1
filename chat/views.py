from django.shortcuts import render


def index(request):
    """Serve the chat page; all chatting happens later over the WebSocket."""
    return render(request, "chat/index.html")
