const ViewStubs = {
  emits: ["msg"],
  data() {
    return { ph: null, temp: null, knife: null, vatCode: "V-东-01" };
  },
  async mounted() {
    await this.reload();
  },
  methods: {
    async reload() {
      try {
        const [p, t, k] = await Promise.all([
          BarkApi.stubsPh(),
          BarkApi.stubsTemp(this.vatCode),
          BarkApi.stubsKnifeCounter(),
        ]);
        this.ph = p;
        this.temp = t;
        this.knife = k;
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async probeTemp() {
      try {
        this.temp = await BarkApi.stubsTemp(this.vatCode);
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async probeKnife() {
      try {
        this.knife = await BarkApi.stubsKnifeCounter();
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
  },
  template: `
  <div>
    <div class="panel">
      <h3>外置浸酸 pH 计（空桩）</h3>
      <p v-if="ph">状态：{{ ph.meta.status }} — {{ ph.meta.note }}</p>
      <p class="msg" v-if="ph && ph.live">{{ ph.live.error }}</p>
    </div>
    <div class="panel">
      <h3>鞣槽浴温探头（空桩）</h3>
      <p v-if="temp">状态：{{ temp.meta.status }} — {{ temp.meta.note }}</p>
      <div class="row">
        <label>槽号<input v-model="vatCode"/></label>
        <button class="btn" @click="probeTemp">试探读取</button>
      </div>
      <p class="msg" v-if="temp && temp.live">{{ temp.live.error }}</p>
    </div>
    <div class="panel">
      <h3>削匀刀次计数器（空桩）</h3>
      <p v-if="knife">状态：{{ knife.meta.status }} — {{ knife.meta.note }}</p>
      <p v-if="knife && knife.live">
        链路：<span class="tag" :class="knife.live.ok ? 'ok' : 'bad'">{{ knife.live.ok ? '接通' : '断讯' }}</span>
      </p>
      <button class="btn" @click="probeKnife">联检探测</button>
      <p class="msg" v-if="knife && knife.live && knife.live.error">{{ knife.live.error }}</p>
      <p style="font-size:0.82rem;color:#c4a574">tannbark-05：断讯时纸卡只能进影子匣，禁抬正式刀次。</p>
    </div>
  </div>
  `,
};
