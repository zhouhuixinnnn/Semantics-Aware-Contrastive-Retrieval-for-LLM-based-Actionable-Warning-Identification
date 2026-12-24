# Score: Semantics-Aware Contrastive Retrieval for LLM-based Actionable Warning Identification

传统 RAG 检索告警先例时偏重代码表层相似，容易召回"看起来像但缺陷机理不同"的例子。Score 用对比学习训练代码编码器（GraphCodeBERT + InfoNCE），让检索按缺陷语义对齐。

## 环境

```bash
conda create -n score python=3.9
conda activate score
pip install torch transformers faiss-cpu openpyxl pandas
```

## 分析指标

1. specificity

   真实 FP 中，被正确判为 FP 的比例。

   - 高 → 模型不乱判 TP，误报少
   - 低 → 把大量真 FP 误判成 TP，误报多
   - 高 specificity + 低 recall → 模型太保守，倾向"一律判 FP"
   - 低 specificity + 高 recall → 模型太激进，倾向"一律判 TP"

2. recall

   所有真实 TP 中，有多少被识别出来。

   - 高 → 不漏报（关键指标）
   - 低 → 漏掉很多真实漏洞
   - recall 很低 → 检索或 LLM 判断能力不足

3. f1

   precision 和 recall 的平衡。

   - 论文主指标（最重要）
   - 高 → 整体性能好

## 数据集构建

1. 数据预处理

```bash
python data/preprocessing/preprocessing.py
```

## 数据增强

2. 准备进行增强的数据

```bash
python augmentation/build_augmentation_dataset.py
```

3. 数据增强

3.1 训练集

```bash
python augmentation/augment.py --input augmentation/train_transform/train_transform.json --output augmentation/train_transform/train_augmented_slice.json --variants 3
```

3.2 验证集

```bash
python augmentation/augment.py --input augmentation/dev_transform/dev_transform.json --output augmentation/dev_transform/dev_augmented_slice.json --variants 1
```

4. 增强后的数据合并

4.1 训练集

```bash
python augmentation/merge_augmented_dataset.py --target train
```

4.2 验证集

```bash
python augmentation/merge_augmented_dataset.py --target dev
```

5. 压缩 message

```bash
python -m data.preprocessing.compress_message
```

## 表示学习

6. 训练对比学习 encoder

```bash
python contrastive_learning/train_contrastive.py
```

7. 构建 embedding

7.1 cl_rag embedding

```bash
python embedding/build_embeddings.py
```

7.2 rag embedding

```bash
python embedding/build_embeddings_rag.py
```

8. 构建 index

8.1 cl_rag index

```bash
python embedding/build_faiss_index.py
```

8.2 rag index

```bash
python embedding/build_faiss_index_rag.py
```

## LLM 交互（cl_rag is our approach）

9. 指定方式交互

```bash
python -m experiments.pipeline --method cl_rag --topk 3
python -m experiments.pipeline --method rag
```

## 数据分析

10. 合并结果

```bash
python evaluation/merge_outputs.py
```

11. 数据分析

```bash
python evaluation/evaluate.py
```

12. 转为 excel

```bash
python evaluation/outputs_to_excel.py --input evaluation/merged_outputs
```
