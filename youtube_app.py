import streamlit as st
from googleapiclient.discovery import build
import pandas as pd
import time

st.set_page_config(
    page_title="유튜브 댓글 수집기",
    page_icon="🎬",
    layout="wide"
)

# API 키
try:
    API_KEY = st.secrets["YOUTUBE_API_KEY"]
except:
    st.error("API 키가 설정되지 않았습니다. Streamlit Cloud Secrets에 YOUTUBE_API_KEY를 추가해주세요.")
    st.stop()

@st.cache_resource
def get_youtube_client():
    return build('youtube', 'v3', developerKey=API_KEY)

def get_video_id(url):
    if 'v=' in url:
        return url.split('v=')[1].split('&')[0]
    elif 'youtu.be/' in url:
        return url.split('youtu.be/')[1].split('?')[0]
    elif 'shorts/' in url:
        return url.split('shorts/')[1].split('?')[0]
    return url

def get_all_comments(video_url, progress_bar, status_text):
    youtube = get_youtube_client()
    video_id = get_video_id(video_url)
    comments = []
    
    try:
        video_response = youtube.videos().list(
            part='statistics,snippet',
            id=video_id
        ).execute()
        
        if not video_response['items']:
            return None, "영상을 찾을 수 없습니다."
        
        video_info = video_response['items'][0]
        total_comments = int(video_info['statistics']['commentCount'])
        video_title = video_info['snippet']['title']
        
        status_text.write(f"**📹 영상:** {video_title}")
        status_text.write(f"**📊 총 댓글 수:** {total_comments:,}개")
        
        request = youtube.commentThreads().list(
            part='snippet,replies',
            videoId=video_id,
            maxResults=100,
            order='time',
            textFormat='plainText'
        )
        
        page_count = 0
        
        while request:
            try:
                response = request.execute()
                page_count += 1
                
                for item in response['items']:
                    comment = item['snippet']['topLevelComment']['snippet']
                    comments.append({
                        '닉네임': comment['authorDisplayName'],
                        '댓글': comment['textDisplay'],
                        '좋아요': comment['likeCount'],
                        '작성일': comment['publishedAt'],
                        '답글수': item['snippet']['totalReplyCount']
                    })
                    
                    if item['snippet']['totalReplyCount'] > 0 and 'replies' in item:
                        for reply in item['replies']['comments']:
                            reply_snippet = reply['snippet']
                            comments.append({
                                '닉네임': f"  ↳ {reply_snippet['authorDisplayName']}",
                                '댓글': reply_snippet['textDisplay'],
                                '좋아요': reply_snippet['likeCount'],
                                '작성일': reply_snippet['publishedAt'],
                                '답글수': 0
                            })
                
                progress = min(len(comments) / total_comments, 1.0)
                progress_bar.progress(progress)
                status_text.write(f"🔄 페이지 {page_count}: {len(comments):,}개 수집 중... ({progress*100:.1f}%)")
                
                if 'nextPageToken' in response:
                    request = youtube.commentThreads().list(
                        part='snippet,replies',
                        videoId=video_id,
                        maxResults=100,
                        pageToken=response['nextPageToken'],
                        order='time',
                        textFormat='plainText'
                    )
                    time.sleep(0.1)
                else:
                    request = None
                    
            except Exception as e:
                status_text.warning(f"⚠️ API 제한 도달: {len(comments):,}개까지 수집 완료")
                break
        
        return pd.DataFrame(comments), video_title
        
    except Exception as e:
        return None, f"오류: {str(e)}"

st.title("🎬 유튜브 댓글 수집기")
st.markdown("---")

with st.sidebar:
    st.header("ℹ️ 사용 방법")
    st.markdown("""
    1. 유튜브 영상 URL 입력
    2. '댓글 수집 시작' 버튼 클릭
    3. 수집 완료 후 CSV 다운로드
    
    **지원 형식:**
    - 일반 영상
    - 유튜브 숏츠
    - 답글 포함
    
    **제한사항:**
    - API 제한으로 약 1,000~1,500개까지 수집 가능
    """)
    st.markdown("---")
    st.markdown("Made with ❤️")

col1, col2 = st.columns([3, 1])

with col1:
    video_url = st.text_input(
        "유튜브 영상 URL을 입력하세요",
        placeholder="https://www.youtube.com/watch?v=..."
    )

with col2:
    st.write("")
    st.write("")
    start_button = st.button("🚀 댓글 수집 시작", type="primary", use_container_width=True)

if start_button and video_url:
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    with st.spinner('댓글을 수집하는 중...'):
        df, result = get_all_comments(video_url, progress_bar, status_text)
    
    if df is not None and not df.empty:
        st.success(f"✅ 총 {len(df):,}개의 댓글을 수집했습니다!")
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("총 댓글 수", f"{len(df):,}개")
        with col2:
            st.metric("평균 좋아요", f"{df['좋아요'].mean():.1f}개")
        with col3:
            st.metric("최다 좋아요", f"{df['좋아요'].max():,}개")
        with col4:
            st.metric("답글 포함", f"{df['답글수'].sum():,}개")
        
        st.markdown("### 📋 수집된 댓글 미리보기")
        st.dataframe(df, use_container_width=True, height=400)
        
        csv = df.to_csv(index=False, encoding='utf-8-sig').encode('utf-8-sig')
        st.download_button(
            label="📥 CSV 파일 다운로드",
            data=csv,
            file_name=f"youtube_comments_{time.strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            use_container_width=True
        )
        
    else:
        st.error(f"❌ {result}")

elif start_button:
    st.warning("⚠️ URL을 입력해주세요!")

st.markdown("---")
st.caption("💡 팁: API 제한으로 모든 댓글을 수집할 수 없을 수 있습니다.")