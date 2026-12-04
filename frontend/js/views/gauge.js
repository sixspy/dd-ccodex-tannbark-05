const ViewGauge = {
  props: { canWrite: Boolean },
  emits: ["msg"],
  data() {
    return {
      sessions: [],
      batches: [],
      form: { session_code: "", batch_id: null, sample_no: "", thick_mm: 1.25, note: "" },
      knife: { status: null, ledger: null },
      knifeForm: { batch_id: null, passes: 1, note: "" },
      cardForm: { card_no: "", passes: 1, note: "" },
    };
  },
  computed: {
    // 削匀页口径：唯计数器接通且回执落在，正式写入口才可写；断讯呈红，不得假绿
    knifeWritable() {
      const s = this.knife.status;
      return !!(s && s.link && s.link.ok && s.writable);
    },
  },
  watch: {
    "knifeForm.batch_id"() {
      this.loadKnife();
    },
  },
  async mounted() {
    await this.reload();
    await this.loadKnife();
  },
  methods: {
    async reload() {
      try {
        const [g, b] = await Promise.all([BarkApi.gaugeList(), BarkApi.batches()]);
        this.sessions = g.items || [];
        this.batches = (b.items || []).filter((x) => x.status === "正式结批" || x.status === "临时结批");
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async loadKnife() {
      try {
        this.knife.status = await BarkApi.knifeStatus(this.knifeForm.batch_id || undefined);
        if (this.knifeForm.batch_id) {
          this.knife.ledger = await BarkApi.knifeLedger(this.knifeForm.batch_id);
        }
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async submitFormalKnife() {
      if (!this.knifeWritable || !this.knifeForm.batch_id) return;
      try {
        const tk = await BarkApi.knifeToken(Number(this.knifeForm.batch_id));
        await BarkApi.knifeFormal({
          batch_id: Number(this.knifeForm.batch_id),
          passes: Number(this.knifeForm.passes),
          receipt_id: (this.knife.status && this.knife.status.receipt_id) || "",
          nonce: tk.nonce,
          note: this.knifeForm.note || "",
        });
        this.$emit("msg", "正式刀次已记");
        await this.loadKnife();
      } catch (e) {
        this.$emit("msg", e.message);
        await this.loadKnife();
      }
    },
    async submitPaperCard() {
      if (!this.knifeForm.batch_id) return;
      try {
        await BarkApi.knifePaperCard({
          batch_id: Number(this.knifeForm.batch_id),
          card_no: this.cardForm.card_no,
          passes: Number(this.cardForm.passes),
          note: this.cardForm.note || "",
        });
        this.$emit("msg", "纸卡已落影子匣（不抬正式刀次）");
        await this.loadKnife();
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
    async record() {
      try {
        await BarkApi.gaugeRecord({
          ...this.form,
          batch_id: Number(this.form.batch_id),
          thick_mm: Number(this.form.thick_mm),
        });
        this.$emit("msg", "厚度检已记");
        await this.reload();
      } catch (e) {
        this.$emit("msg", e.message);
      }
    },
  },
  template: `
  <div>
    <div class="panel">
      <h3>削匀刀次计数</h3>
      <p style="font-size:0.82rem;color:#c4a574">纸卡只能进影子匣，接通回执未落禁抬正式刀次。</p>
      <p v-if="knife.status">
        计数器链路：
        <span class="tag" :class="knifeWritable ? 'ok' : 'bad'">{{ knifeWritable ? '接通' : '断讯' }}</span>
        <span v-if="!knifeWritable" style="color:#d98a8a;font-size:0.82rem">断讯：正式写入口禁用，纸卡只进影子匣</span>
      </p>
      <div class="row" v-if="canWrite">
        <label>鞣场次<select v-model="knifeForm.batch_id"><option :value="null">择场次</option>
          <option v-for="b in batches" :key="b.id" :value="b.id">{{ b.batch_code }}</option></select></label>
        <label>刀次<input type="number" step="1" min="1" v-model.number="knifeForm.passes"/></label>
        <button class="btn" :disabled="!knifeWritable" @click="submitFormalKnife">记正式刀次</button>
        <button class="btn btn-ghost" @click="loadKnife">刷链路</button>
      </div>
      <div class="row" v-if="canWrite">
        <label>纸卡号<input v-model="cardForm.card_no"/></label>
        <label>纸卡刀次<input type="number" step="1" min="1" v-model.number="cardForm.passes"/></label>
        <button class="btn" @click="submitPaperCard">纸卡落影子匣</button>
      </div>
      <table class="data" v-if="knife.ledger">
        <thead><tr><th>匣</th><th>单/卡号</th><th>刀次</th><th>链路</th><th>经手</th></tr></thead>
        <tbody>
          <tr v-for="r in knife.ledger.formal" :key="'f'+r.id">
            <td><span class="tag ok">正式</span></td><td>{{ r.receipt_id }}</td>
            <td>{{ r.passes }}</td><td>接通</td><td>{{ r.operator }}</td>
          </tr>
          <tr v-for="r in knife.ledger.shadow" :key="'s'+r.id">
            <td><span class="tag bad">影子</span></td><td>{{ r.card_no }}</td>
            <td>{{ r.passes }}</td><td>{{ r.link_state }}</td><td>{{ r.operator }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="panel">
      <h3>厚度检选</h3>
      <p style="font-size:0.82rem;color:#c4a574">未合格检厚不得进入裁样发运扣面积。</p>
      <table class="data">
        <thead><tr><th>单号</th><th>鞣场次</th><th>样片</th><th>毫米</th><th>判定</th><th>合格</th></tr></thead>
        <tbody>
          <tr v-for="s in sessions" :key="s.id">
            <td>{{ s.session_code }}</td><td>{{ s.batch_code }}</td><td>{{ s.sample_no }}</td>
            <td>{{ s.thick_mm }}</td><td>{{ s.verdict }}</td>
            <td><span class="tag" :class="s.pass_flag?'ok':'bad'">{{ s.pass_flag?'合格':'不合格' }}</span></td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="panel" v-if="canWrite">
      <h3>登记测厚</h3>
      <div class="row">
        <label>检单号<input v-model="form.session_code"/></label>
        <label>鞣场次<select v-model="form.batch_id"><option :value="null">已结批</option>
          <option v-for="b in batches" :key="b.id" :value="b.id">{{ b.batch_code }}</option></select></label>
        <label>样片号<input v-model="form.sample_no"/></label>
        <label>厚度mm<input type="number" step="0.01" v-model.number="form.thick_mm"/></label>
        <button class="btn" @click="record">保存</button>
      </div>
    </div>
  </div>
  `,
};
