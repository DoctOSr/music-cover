<script setup lang="ts">
/** 独立工具 · 音色转换：上传一段人声 → 模型/保存点（可试听/设为当前/导入模型）→ 参数 → convert_file → 试听/显示/清理。 */
import AppIcon from '@/components/AppIcon.vue'
import PageHeader from '@/components/PageHeader.vue'
import VoiceWorkbench from '@/components/VoiceWorkbench.vue'
import { navigateTo } from '@/lib/store'
</script>

<template>
  <div class="page-stack" data-testid="page-tool-voice">
    <PageHeader
      eyebrow="TOOL · 独立使用"
      title="音色转换"
      desc="上传一段人声文件，选择 RVC 模型与保存点（可逐个试听、设为当前，也可导入自己的模型），直接转换成新文件；结果保存在工作区，不依赖当前项目。"
      back-label="返回首页"
      @back="navigateTo('home')"
    >
      <template #actions>
        <button type="button" class="btn" @click="navigateTo('tool-train')">
          <AppIcon name="train" :size="14" /> 训练新音色
        </button>
        <button type="button" class="btn" @click="navigateTo('tool-separate')">
          <AppIcon name="separate" :size="14" /> 先去分离人声
        </button>
      </template>
    </PageHeader>

    <VoiceWorkbench mode="file" />

    <div class="card card-pad tip-card">
      <div class="page-section-title" style="font-size: 13px"><AppIcon name="info" :size="15" /> 关于独立音色转换</div>
      <div class="tip-grid">
        <div class="tip-item"><b>不依赖项目</b>：适合临时给一段人声换声；上传的文件会复制到工作区 <code class="inline-code">uploads/</code>，结果写到 <code class="inline-code">tools/convert/</code>。</div>
        <div class="tip-item"><b>保存点试听</b>：右侧「模型库」可试听每个保存点、缺试听时用当前上传的人声作参考生成试听；「设为当前」会成为该模型的默认保存点。</div>
        <div class="tip-item"><b>导入自己的模型</b>：点击模型库的「导入模型」，选择 .pth（可多个保存点）、可选 .index 与参考音频；同名模型不会覆盖。</div>
        <div class="tip-item"><b>结果处理</b>：转换结果可试听、在 Finder 显示；结果列表保存在本机会话中，切换页面后返回仍在；文件本身保留在工作区。</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.tip-card {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.tip-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px 16px;
}

.tip-item {
  font-size: 11.5px;
  color: var(--muted);
  line-height: 1.65;
}

.tip-item b {
  color: var(--text-2);
  font-weight: 700;
}

.inline-code {
  font-family: var(--mono);
  font-size: 11px;
  padding: 1px 5px;
  border-radius: 5px;
  background: rgba(77, 163, 255, 0.14);
  color: #9ecbff;
  border: 1px solid rgba(77, 163, 255, 0.24);
}

@media (max-width: 720px) {
  .tip-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
