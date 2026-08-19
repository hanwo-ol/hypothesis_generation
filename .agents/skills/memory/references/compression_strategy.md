# Compression Strategy
- 요약 시 보존해야 할 메타데이터: 주요 결정 내역, 거절된 가설 목록, 성능 지표
- 벡터 DB 청크 크기: `chunk_size_tokens` 토큰, 오버랩 `chunk_overlap_tokens` 토큰 (설정 파일 참조)