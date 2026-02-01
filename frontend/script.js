document.addEventListener('DOMContentLoaded', () => {
    const chatArea = document.getElementById('chatArea');
    const messageInput = document.getElementById('messageInput');
    const sendBtn = document.getElementById('sendBtn');

    // Auto-resize textarea
    messageInput.addEventListener('input', function() {
        this.style.height = 'auto';
        this.style.height = (this.scrollHeight) + 'px';
        if (this.value.trim() === '') {
            this.style.height = 'auto';
        }
    });

    // Handle send button click
    sendBtn.addEventListener('click', sendMessage);

    // Handle Enter key (Shift+Enter for new line)
    messageInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    async function sendMessage() {
        const text = messageInput.value.trim();
        if (text) {
            // Add user message
            addMessage(text, 'user');
            
            // Clear input
            messageInput.value = '';
            messageInput.style.height = 'auto';
            
            // Show thinking indicator
            let thinkingMsg = showThinking();
            let currentSystemMsg = null;
            let todoListContainer = null;
            
            try {
                // Call backend API with streaming
                const response = await fetch('http://127.0.0.1:8000/chat', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({ message: text })
                });

                if (!response.ok) {
                    throw new Error('Network response was not ok');
                }

                // Create a reader for the stream
                const reader = response.body.getReader();
                const decoder = new TextDecoder();
                let buffer = '';

                while (true) {
                    const { done, value } = await reader.read();
                    if (done) break;

                    buffer += decoder.decode(value, { stream: true });
                    const lines = buffer.split('\n');
                    
                    // Process all complete lines
                    buffer = lines.pop() || '';

                    for (const line of lines) {
                        if (!line.trim()) continue;
                        
                        try {
                            const data = JSON.parse(line);
                            
                            switch (data.type) {
                                case 'status':
                                    // Remove thinking bubbles if exist
                                    if (thinkingMsg) {
                                        const textSpan = thinkingMsg.querySelector('.bubble span');
                                        if (textSpan) textSpan.textContent = data.content;
                                    }
                                    break;

                                case 'plan':
                                    // Received plan, create TODO list
                                    if (thinkingMsg) {
                                        thinkingMsg.remove();
                                        thinkingMsg = null;
                                    }
                                    
                                    // Create a new system message for the plan
                                    currentSystemMsg = createSystemMessage();
                                    todoListContainer = document.createElement('div');
                                    todoListContainer.className = 'todo-list';
                                    
                                    data.tasks.forEach(task => {
                                        const item = document.createElement('div');
                                        item.className = 'todo-item pending';
                                        item.id = `task-${task.id}`;
                                        item.innerHTML = `
                                            <div class="todo-checkbox"></div>
                                            <div class="todo-text">${task.task}</div>
                                        `;
                                        todoListContainer.appendChild(item);
                                    });
                                    
                                    currentSystemMsg.querySelector('.bubble').appendChild(todoListContainer);
                                    break;

                                case 'task_start':
                                    // Mark task as in progress (optional visual cue)
                                    const taskEl = document.getElementById(`task-${data.task_id}`);
                                    if (taskEl) {
                                        taskEl.classList.remove('pending');
                                        taskEl.classList.add('running');
                                        // Scroll to keep it visible
                                        taskEl.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
                                    }
                                    break;

                                case 'task_finish':
                                    // Mark task as done
                                    const doneTaskEl = document.getElementById(`task-${data.task_id}`);
                                    if (doneTaskEl) {
                                        doneTaskEl.classList.remove('running');
                                        doneTaskEl.classList.add('completed');
                                    }
                                    break;

                                case 'final_answer':
                                    // Display final answer in a new bubble
                                    addMessage(data.content, 'system');
                                    break;
                                    
                                case 'error':
                                    console.error('Backend error:', data.content);
                                    addMessage(`Error: ${data.content}`, 'system');
                                    break;
                            }
                        } catch (e) {
                            console.error('Error parsing JSON line:', e);
                        }
                    }
                }

            } catch (error) {
                console.error('Error:', error);
                if (thinkingMsg) thinkingMsg.remove();
                addMessage('Error connecting to backend.', 'system');
            }
        }
    }

    function createSystemMessage() {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message system-message';
        
        const bubbleDiv = document.createElement('div');
        bubbleDiv.className = 'bubble';
        
        messageDiv.appendChild(bubbleDiv);
        chatArea.appendChild(messageDiv);
        chatArea.scrollTop = chatArea.scrollHeight;
        
        return messageDiv;
    }

    function addMessage(text, type) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${type}-message`;
        
        const bubbleDiv = document.createElement('div');
        bubbleDiv.className = 'bubble';
        
        // Handle newlines in text
        bubbleDiv.innerText = text;
        
        messageDiv.appendChild(bubbleDiv);
        chatArea.appendChild(messageDiv);
        
        // Scroll to bottom
        chatArea.scrollTop = chatArea.scrollHeight;
        
        return messageDiv;
    }

    function showThinking() {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message system-message';
        
        const bubbleDiv = document.createElement('div');
        bubbleDiv.className = 'bubble thinking-dots';
        
        // Create text and dots structure
        const textSpan = document.createElement('span');
        textSpan.textContent = '思考中';
        
        const dot1 = document.createElement('span');
        dot1.className = 'dot';
        dot1.textContent = '.';
        
        const dot2 = document.createElement('span');
        dot2.className = 'dot';
        dot2.textContent = '.';
        
        const dot3 = document.createElement('span');
        dot3.className = 'dot';
        dot3.textContent = '.';
        
        bubbleDiv.appendChild(textSpan);
        bubbleDiv.appendChild(dot1);
        bubbleDiv.appendChild(dot2);
        bubbleDiv.appendChild(dot3);
        
        messageDiv.appendChild(bubbleDiv);
        chatArea.appendChild(messageDiv);
        
        // Scroll to bottom
        chatArea.scrollTop = chatArea.scrollHeight;
        
        return messageDiv;
    }
});