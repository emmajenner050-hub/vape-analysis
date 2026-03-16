import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from wordcloud import WordCloud
import matplotlib.pyplot as plt
from matplotlib_venn import venn2
from collections import Counter
import matplotlib as mpl

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'WenQuanYi Micro Hei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

# 获取中文字体路径（用于词云）
import matplotlib.font_manager as fm
def get_chinese_font():
    font_list = fm.findSystemFonts()
    for font in font_list:
        try:
            prop = fm.FontProperties(fname=font)
            if 'SimHei' in prop.get_name() or 'Microsoft YaHei' in prop.get_name() or 'WenQuanYi' in prop.get_name():
                return font
        except:
            continue
    return None

chinese_font_path = get_chinese_font()

st.set_page_config(page_title="电子烟行业上新分析", layout="wide")
st.title("📊 电子烟品牌上新趋势与口味分析")
st.markdown("基于2025年8月至2026年3月头部品牌(Geekbar)及其他品牌的上新数据")

@st.cache_data
def load_and_preprocess():
    file_path = "2025下半年-2026年产品上新数据收集—20260313.xlsx"
    df_other = pd.read_excel(file_path, sheet_name="vaping 360近半年产品上新总结", header=0)
    df_geek = pd.read_excel(file_path, sheet_name="头部品牌Geekbar最新上新产品收集", header=0)

    # ------------------ 处理表1：其他品牌 ------------------
    # 前向填充基础信息
    df_other[['产品', '品牌', '上新地区', '产品类型', '上市时间', '官网介绍页']] = df_other[['产品', '品牌', '上新地区', '产品类型', '上市时间', '官网介绍页']].ffill()
    df_other['口味'] = df_other['口味'].replace('—', np.nan)

    # 合并口味元素
    def combine_elements(row):
        elems = []
        for col in ['口味组合元素', '口味组合元素.1', '口味组合元素.2', '口味组合元素.3']:
            if col in row and pd.notna(row[col]) and row[col] != '—':
                elems.append(str(row[col]).strip())
        return elems
    df_other['口味元素列表'] = df_other.apply(combine_elements, axis=1)
    df_other['品牌类别'] = '其他品牌'

    # ------------------ 处理表2：Geekbar ------------------
    # 先重命名地区列为“上新地区”
    df_geek.rename(columns={'上市地区': '上新地区'}, inplace=True)
    df_geek[['产品', '上新地区', '产品类型', '上市时间', '官网介绍页']] = df_geek[['产品', '上新地区', '产品类型', '上市时间', '官网介绍页']].ffill()
    def combine_elements_geek(row):
        elems = []
        for col in ['口味组成元素', '口味组成元素.1', '口味组成元素.2']:
            if col in row and pd.notna(row[col]) and row[col] != '—':
                elems.append(str(row[col]).strip())
        return elems
    df_geek['口味元素列表'] = df_geek.apply(combine_elements_geek, axis=1)
    df_geek['品牌'] = 'Geekbar'
    df_geek['品牌类别'] = '头部品牌'

    # ------------------ 合并 ------------------
    common_cols = ['产品', '品牌', '上新地区', '产品类型', '上市时间', '官网介绍页', '口味', '口味元素列表', '品牌类别']
    df_other = df_other[common_cols]
    df_geek = df_geek[common_cols]
    df = pd.concat([df_other, df_geek], ignore_index=True)

    # 统一处理日期
    df['上市时间'] = pd.to_datetime(df['上市时间'])
    df['上市年月'] = df['上市时间'].dt.to_period('M').astype(str)
    df['产品ID'] = df['品牌'] + ' - ' + df['产品']
    df['口味'] = df['口味'].str.strip()

    # ---------- 解析地区列表（支持复合地区） ----------
    def parse_regions(region_str):
        if pd.isna(region_str) or region_str == '—':
            return []
        # 替换常见分隔符为逗号
        region_str = str(region_str).replace('、', ',').replace('，', ',').replace(' ', ',').replace('/', ',')
        # 按逗号拆分，去除空白，过滤空字符串
        regions = [r.strip() for r in region_str.split(',') if r.strip()]
        return regions

    df['地区列表'] = df['上新地区'].apply(parse_regions)

    # 口味频次统计（排除空口味）
    flavor_counter = Counter(df['口味'].dropna())

    # 口味元素频次
    all_elements = []
    for elems in df['口味元素列表']:
        if elems:
            all_elements.extend([e.lower().strip() for e in elems])
    element_counter = Counter(all_elements)

    return df, element_counter, flavor_counter

df, element_counter, flavor_counter = load_and_preprocess()

# 检查地区数据
if df['地区列表'].apply(len).sum() == 0:
    st.sidebar.error("⚠️ 地区数据为空，请检查 Excel 中“上新地区”列是否正确填充。")
else:
    all_regions = sorted(set([r for sublist in df['地区列表'] for r in sublist]))
    st.sidebar.success(f"✅ 共加载 {len(all_regions)} 个独立地区")

# 侧边栏筛选
st.sidebar.header("筛选控制")
brand_cat = st.sidebar.multiselect("品牌类别", options=df['品牌类别'].unique(), default=df['品牌类别'].unique())
selected_brands = st.sidebar.multiselect("品牌 (可多选)", options=df['品牌'].unique(), default=[])
selected_region = st.sidebar.multiselect("上新地区", options=all_regions, default=all_regions if all_regions else [])
date_range = st.sidebar.slider("上市时间范围", 
                                min_value=df['上市时间'].min().date(), 
                                max_value=df['上市时间'].max().date(),
                                value=(df['上市时间'].min().date(), df['上市时间'].max().date()))

# 应用筛选
mask = (df['品牌类别'].isin(brand_cat))
if selected_brands:
    mask &= (df['品牌'].isin(selected_brands))
if selected_region:
    mask &= df['地区列表'].apply(lambda regions: any(r in selected_region for r in regions))
mask &= (df['上市时间'].dt.date >= date_range[0]) & (df['上市时间'].dt.date <= date_range[1])
df_filtered = df[mask]

# 选项卡
tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
    "📦 品牌上新概览", "🍭 口味分析", "📈 时间趋势", "🌍 地区分布", 
    "🔍 品牌对比", "🥧 产品类型", "🎯 高频元素"
])

with tab1:
    st.header("品牌上新数量榜")
    brand_count = df_filtered.drop_duplicates('产品ID')['品牌'].value_counts().reset_index()
    brand_count.columns = ['品牌', '上新数量']
    fig = px.bar(brand_count.head(20), x='上新数量', y='品牌', orientation='h',
                 title="Top 20 品牌上新数量",
                 color='品牌', color_discrete_sequence=px.colors.qualitative.Set3)
    fig.update_layout(yaxis={'categoryorder':'total ascending'})
    st.plotly_chart(fig, width='stretch')

    st.subheader("产品类型上新分布")
    type_counts = df_filtered.drop_duplicates('产品ID')['产品类型'].value_counts()
    fig_pie = px.pie(values=type_counts.values, names=type_counts.index, title="产品类型占比 (整体)")
    st.plotly_chart(fig_pie, width='stretch')

    cat_type = df_filtered.drop_duplicates('产品ID').groupby(['品牌类别', '产品类型']).size().reset_index(name='数量')
    fig_bar = px.bar(cat_type, x='品牌类别', y='数量', color='产品类型', barmode='stack',
                     title="头部品牌 vs 其他品牌 产品类型分布")
    st.plotly_chart(fig_bar, width='stretch')

with tab2:
    st.header("口味名称频次 (Top 20)")
    flavor_df = pd.DataFrame(flavor_counter.most_common(20), columns=['口味', '频次'])
    fig_flavor = px.bar(flavor_df, x='频次', y='口味', orientation='h',
                        title="最常出现的口味名称", color='频次', color_continuous_scale='Blues')
    fig_flavor.update_layout(yaxis={'categoryorder':'total ascending'})
    st.plotly_chart(fig_flavor, width='stretch')

    st.subheader("口味名称词云")
    wordcloud_text = ' '.join(flavor_counter.keys())
    if chinese_font_path:
        wordcloud = WordCloud(width=800, height=400, background_color='white', font_path=chinese_font_path).generate(wordcloud_text)
    else:
        wordcloud = WordCloud(width=800, height=400, background_color='white').generate(wordcloud_text)
    fig, ax = plt.subplots()
    ax.imshow(wordcloud, interpolation='bilinear')
    ax.axis('off')
    st.pyplot(fig)

    st.subheader("头部品牌 vs 其他品牌口味重合分析")
    geek_flavors = set(df[df['品牌类别']=='头部品牌']['口味'].dropna().unique())
    other_flavors = set(df[df['品牌类别']=='其他品牌']['口味'].dropna().unique())
    fig_venn, ax_venn = plt.subplots()
    venn2([geek_flavors, other_flavors], set_labels=('Geekbar', '其他品牌'))
    st.pyplot(fig_venn)

    with st.expander("点击查看共有/独有口味列表"):
        col1, col2, col3 = st.columns(3)
        with col1:
            st.write("**Geekbar独有**", geek_flavors - other_flavors)
        with col2:
            st.write("**其他品牌独有**", other_flavors - geek_flavors)
        with col3:
            st.write("**共有**", geek_flavors & other_flavors)

with tab3:
    st.header("产品上新月份趋势")
    time_series = df_filtered.drop_duplicates('产品ID').groupby(['上市年月', '品牌类别']).size().reset_index(name='数量')
    fig_line = px.line(time_series, x='上市年月', y='数量', color='品牌类别',
                       title="每月上新数量 (按品牌类别)", markers=True)
    st.plotly_chart(fig_line, width='stretch')

    st.subheader("多品牌时间对比")
    brand_time = df_filtered.drop_duplicates('产品ID').groupby(['上市年月', '品牌']).size().reset_index(name='数量')
    all_brands = df['品牌'].unique().tolist()
    default_brands = [b for b in ['Geekbar', 'OXBAR', 'VAPORESSO'] if b in all_brands][:3]
    if not default_brands:
        default_brands = all_brands[:3] if len(all_brands) >=3 else all_brands
    brands_for_line = st.multiselect("选择要对比的品牌", options=all_brands, default=default_brands)
    if brands_for_line:
        brand_time_filtered = brand_time[brand_time['品牌'].isin(brands_for_line)]
        fig_multi = px.line(brand_time_filtered, x='上市年月', y='数量', color='品牌',
                            title="所选品牌每月上新趋势", markers=True)
        st.plotly_chart(fig_multi, width='stretch')

with tab4:
    st.header("产品类型 × 上新地区")
    # 展开地区列表
    product_region = df_filtered.drop_duplicates('产品ID')[['产品ID', '产品类型', '地区列表']].copy()
    product_region = product_region.explode('地区列表').dropna(subset=['地区列表'])
    region_type = product_region.groupby(['地区列表', '产品类型']).size().reset_index(name='数量')
    fig_region = px.bar(region_type, x='地区列表', y='数量', color='产品类型', barmode='stack',
                        title="各地区不同产品类型数量")
    st.plotly_chart(fig_region, width='stretch')

    st.subheader("品牌 × 上新地区")
    product_brand_region = df_filtered.drop_duplicates('产品ID')[['产品ID', '品牌', '地区列表']].copy()
    product_brand_region = product_brand_region.explode('地区列表').dropna(subset=['地区列表'])
    brand_region = product_brand_region.groupby(['品牌', '地区列表']).size().reset_index(name='数量')
    top_brands = product_brand_region['品牌'].value_counts().head(15).index
    brand_region_top = brand_region[brand_region['品牌'].isin(top_brands)]
    fig_brand_region = px.bar(brand_region_top, x='品牌', y='数量', color='地区列表',
                              title="各品牌在不同地区的上新数量 (Top 15品牌)")
    st.plotly_chart(fig_brand_region, width='stretch')

with tab5:
    st.header("品牌上新时间线对比")
    brand_comp = df_filtered.drop_duplicates('产品ID').groupby(['品牌', '上市年月']).size().reset_index(name='数量')
    all_brands_comp = df['品牌'].unique().tolist()
    brands_comp = st.selectbox("选择品牌1", options=all_brands_comp, index=0)
    brands_comp2 = st.selectbox("选择品牌2", options=all_brands_comp, index=min(1, len(all_brands_comp)-1))
    comp_data = brand_comp[(brand_comp['品牌']==brands_comp) | (brand_comp['品牌']==brands_comp2)]
    fig_comp = px.bar(comp_data, x='上市年月', y='数量', color='品牌', barmode='group',
                      title=f"{brands_comp} vs {brands_comp2} 每月上新对比")
    st.plotly_chart(fig_comp, width='stretch')

with tab6:
    st.header("产品类型分布细节")
    type_df = df_filtered.drop_duplicates('产品ID')['产品类型'].value_counts().reset_index()
    type_df.columns = ['产品类型', '数量']
    fig_type_detail = px.pie(type_df, values='数量', names='产品类型', title="整体产品类型占比")
    st.plotly_chart(fig_type_detail, width='stretch')

    cat_type_perc = df_filtered.drop_duplicates('产品ID').groupby(['品牌类别', '产品类型']).size().reset_index(name='数量')
    fig_cat_type = px.bar(cat_type_perc, x='品牌类别', y='数量', color='产品类型', 
                          text_auto=True, title="品牌类别内产品类型分布")
    st.plotly_chart(fig_cat_type, width='stretch')

with tab7:
    st.header("口味组成元素频次 (Top 20)")
    elem_df = pd.DataFrame(element_counter.most_common(20), columns=['元素', '频次'])
    fig_elem = px.bar(elem_df, x='频次', y='元素', orientation='h',
                      title="最常出现的口味元素 (如冰、莓果等)", color='频次', color_continuous_scale='Reds')
    fig_elem.update_layout(yaxis={'categoryorder':'total ascending'})
    st.plotly_chart(fig_elem, width='stretch')

    st.subheader("口味元素词云")
    elem_text = ' '.join(element_counter.keys())
    if chinese_font_path:
        wordcloud_elem = WordCloud(width=800, height=400, background_color='white', font_path=chinese_font_path).generate(elem_text)
    else:
        wordcloud_elem = WordCloud(width=800, height=400, background_color='white').generate(elem_text)
    fig, ax = plt.subplots()
    ax.imshow(wordcloud_elem, interpolation='bilinear')
    ax.axis('off')
    st.pyplot(fig)

    st.subheader("Geekbar 高频口味元素")
    geek_elems = []
    for elems in df[df['品牌']=='Geekbar']['口味元素列表']:
        if elems:
            geek_elems.extend([e.lower() for e in elems])
    geek_counter = Counter(geek_elems)
    geek_elem_df = pd.DataFrame(geek_counter.most_common(10), columns=['元素', '频次'])
    fig_geek_elem = px.bar(geek_elem_df, x='频次', y='元素', orientation='h', title="Geekbar Top 10 口味元素")
    st.plotly_chart(fig_geek_elem, width='stretch')

    st.subheader("Geekbar 高频口味名称")
    geek_flavor_counter = Counter(df[df['品牌']=='Geekbar']['口味'].dropna())
    geek_flavor_df = pd.DataFrame(geek_flavor_counter.most_common(10), columns=['口味', '频次'])
    fig_geek_flavor = px.bar(geek_flavor_df, x='频次', y='口味', orientation='h', title="Geekbar Top 10 口味名称")
    st.plotly_chart(fig_geek_flavor, width='stretch')

with st.expander("查看原始数据（筛选后）"):
    st.dataframe(df_filtered.drop_duplicates('产品ID')[['产品', '品牌', '产品类型', '上新地区', '上市时间', '口味']])