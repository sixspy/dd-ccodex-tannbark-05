const ViewHandbook = {
  emits: ["msg"],
  data() {
    return { steps: [], tannins: [], glossary: [], handover: [] };
  },
  async mounted() {
    try {
      const r = await BarkApi.handbook();
      this.steps = (r.data && r.data.steps) || [];
      this.tannins = (r.data && r.data.tannins) || [];
      this.glossary = r.glossary || [];
      this.handover = r.handover || [];
    } catch (e) {
      this.$emit("msg", e.message);
    }
  },
  template: `
  <div>
    <div class="panel" v-for="h in handover" :key="h.incident_id">
      <h3>交接簿 · {{ h.shift }} · {{ h.incident_id }}</h3>
      <p style="font-size:0.88rem;line-height:1.8;color:#e8dcc8">
        事故：<strong>{{ h.incident }}</strong><br/>
        主链路：{{ h.chain }}<br/>
        独核句：{{ h.core_rule }}<br/>
        取舍：{{ h.decision }}<br/>
        争用键：<strong>{{ h.contention_key }}</strong>
      </p>
      <h4 style="color:#c4a574">正确性口径（写死）</h4>
      <ol style="font-size:0.84rem;line-height:1.7;color:#e8dcc8">
        <li v-for="(c, i) in h.correctness" :key="i">{{ c }}</li>
      </ol>
      <h4 style="color:#c4a574">对照栏</h4>
      <table class="data">
        <thead>
          <tr>
            <th>对照项</th>
            <th>甲 · {{ h.compare_columns['甲'] }}</th>
            <th>乙 · {{ h.compare_columns['乙'] }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in h.compare" :key="row.item">
            <td>{{ row.item }}</td><td>{{ row['甲'] }}</td><td>{{ row['乙'] }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="panel">
      <h3>鞣制工序文书</h3>
      <table class="data">
        <thead><tr><th>步</th><th>工序</th><th>说明</th></tr></thead>
        <tbody>
          <tr v-for="s in steps" :key="s.step">
            <td>{{ s.step }}</td><td>{{ s.name }}</td><td>{{ s.desc }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="panel">
      <h3>鞣剂类型</h3>
      <table class="data">
        <thead><tr><th>代码</th><th>名称</th><th>pH带</th><th>备注</th></tr></thead>
        <tbody>
          <tr v-for="t in tannins" :key="t.code">
            <td>{{ t.code }}</td><td>{{ t.name }}</td><td>{{ t.ph_range }}</td><td>{{ t.note }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="panel">
      <h3>术语摘编</h3>
      <div class="glossary-list">
        <div v-for="g in glossary" :key="g.term" style="margin-bottom:8px">
          <strong style="color:#c4a574">{{ g.term }}</strong>：{{ g.defn }}
        </div>
      </div>
    </div>
  </div>
  `,
};
