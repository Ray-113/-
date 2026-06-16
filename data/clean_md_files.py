import os
import re
import json 

def clean_to_chunks(filepath,category):
    """将markdown文件切分为文本片段"""
    #读取文件 'r'：只读
    with open(filepath,'r',encoding='utf-8') as f:
        content=f.read()   

    ## 按数字标题分割
    pattern = r'\n(\d+\.\s+[^\n]+)'
    chunks = re.split(pattern, content)

    # 处理每个片段
    result=[]
    for i in range(1,len(chunks),2):
        if i+1<len(chunks):
            title=chunks[i].strip()
            body=chunks[i+1].strip()

            #清理body
            body = re.sub(r'={3,}', '', body)  # 移除 === 分隔线
            body = re.sub(r'[一二三四五六七八九十]+、[^\n]+\n={3,}', '', body)  # 移除分类标题
    
        #构建结构化数据
        result.append({
            "id":f"{category}_{title.replace('.', '_').replace(' ', '_')}",
            "title":title,
            "content":body,
            "category":category,
            "source":filepath
        })    
    return result

# 执行清洗
all_chunks=[]

for category,filename in [
    ("健身动作库","D:/vscode/code_space/pro1/A3_实战项目/data/健身动作库.md"),
    ("营养知识点","D:/vscode/code_space/pro1/A3_实战项目/data/营养知识点.md"),
    ("常见问题","D:/vscode/code_space/pro1/A3_实战项目/data/常见问题.md"),
    ("安全警告词","D:/vscode/code_space/pro1/A3_实战项目/data/安全警告词.md"),
]:
    chunks=clean_to_chunks(filename,category)
    all_chunks.extend(chunks)
    print(f"{category}:{len(chunks)}条")

# 保存为json  "w":写入
with open("chunks.json","w",encoding='utf-8') as f:
    json.dump(all_chunks,f,ensure_ascii=False,indent=2)

print(f"总计:{len(all_chunks)}个文本片段")        
    