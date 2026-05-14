<template>
  <div class="page">
    <div class="chat-card">
      <h1>Консультант по ЧС</h1>
      <p class="subtitle">Пошаговые инструкции на основе ваших ответов</p>

      <div class="messages" ref="messagesBox">
        <div
          v-for="(item, index) in messages"
          :key="index"
          :class="['msg', item.role === 'user' ? 'user' : 'bot']"
        >
          <div class="role">{{ item.role === "user" ? "Вы" : "Бот" }}</div>
          <div class="text">{{ item.text }}</div>
        </div>
      </div>

      <form class="input-row" @submit.prevent="sendMessage">
        <input
          v-model="input"
          type="text"
          placeholder="Опишите ситуацию или напишите: да / нет / сброс"
          :disabled="loading"
        />
        <button type="submit" :disabled="loading || !input.trim()">
          {{ loading ? "..." : "Отправить" }}
        </button>
      </form>
    </div>
  </div>
</template>

<script>
export default {
  name: "App",
  data() {
    return {
      apiUrl: "http://127.0.0.1:8000/api/chat",
      sessionId: null,
      input: "",
      loading: false,
      messages: [],
    };
  },
  mounted() {
    this.initChat();
  },
  methods: {
    async initChat() {
      await this.sendToApi("");
    },
    async sendMessage() {
      const text = this.input.trim();
      if (!text || this.loading) return;

      this.messages.push({ role: "user", text });
      this.input = "";
      await this.sendToApi(text);
    },
    async sendToApi(message) {
      this.loading = true;
      try {
        const response = await fetch(this.apiUrl, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            session_id: this.sessionId,
            message,
          }),
        });

        if (!response.ok) {
          throw new Error("API error");
        }

        const data = await response.json();
        this.sessionId = data.session_id;
        this.messages.push({ role: "bot", text: data.reply });
      } catch (error) {
        this.messages.push({
          role: "bot",
          text: "Ошибка соединения с сервером. Проверьте, что Python API запущен на 127.0.0.1:8000.",
        });
      } finally {
        this.loading = false;
        this.$nextTick(() => {
          const box = this.$refs.messagesBox;
          if (box) box.scrollTop = box.scrollHeight;
        });
      }
    },
  },
};
</script>

<style>
* {
  box-sizing: border-box;
}

body {
  margin: 0;
}

.page {
  min-height: 100vh;
  padding: 20px;
  background: linear-gradient(135deg, #eef6ff, #f9fbff);
  font-family: "Segoe UI", Tahoma, sans-serif;
  display: flex;
  align-items: center;
  justify-content: center;
}

.chat-card {
  width: 100%;
  max-width: 760px;
  background: #ffffff;
  border-radius: 14px;
  padding: 20px;
  box-shadow: 0 10px 30px rgba(30, 55, 90, 0.12);
}

h1 {
  margin: 0;
  font-size: 28px;
}

.subtitle {
  margin-top: 8px;
  color: #54637a;
}

.messages {
  margin-top: 16px;
  height: 420px;
  overflow-y: auto;
  padding: 12px;
  background: #f5f8fc;
  border-radius: 10px;
  border: 1px solid #dce7f5;
}

.msg {
  max-width: 85%;
  margin-bottom: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  white-space: pre-wrap;
}

.msg .role {
  font-size: 12px;
  opacity: 0.7;
  margin-bottom: 4px;
}

.msg.user {
  margin-left: auto;
  background: #d7e9ff;
}

.msg.bot {
  margin-right: auto;
  background: #ffffff;
  border: 1px solid #dbe8f8;
}

.input-row {
  margin-top: 14px;
  display: flex;
  gap: 10px;
}

input {
  flex: 1;
  height: 42px;
  padding: 0 12px;
  border-radius: 8px;
  border: 1px solid #c9d7ec;
  outline: none;
}

button {
  height: 42px;
  min-width: 120px;
  border: none;
  border-radius: 8px;
  background: #1f6feb;
  color: white;
  font-weight: 600;
  cursor: pointer;
}

button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

@media (max-width: 640px) {
  .chat-card {
    padding: 14px;
  }

  h1 {
    font-size: 22px;
  }

  .messages {
    height: 58vh;
  }

  .input-row {
    flex-direction: column;
  }

  button {
    width: 100%;
  }
}
</style>
