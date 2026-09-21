import axios from 'axios'

const client = axios.create({
  baseURL: '/api',
  timeout: 20000,
})

client.interceptors.request.use((config) => {
  const token = localStorage.getItem('sk_auth_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

export interface CategoryOut {
  code: string
  name: string
  icon: string
  description: string
  posts_count: number
}

export interface AuthorInfo {
  user_id: string
  nickname: string
  avatar_url: string
  role_tag: string
}

export interface CommentOut {
  comment_id: string
  post_id: string
  content: string
  likes_count: number
  created_at: string
  author: AuthorInfo
}

export interface PostOut {
  post_id: string
  category_code: string
  category_name: string
  title: string
  content: string
  summary: string
  tags: string[]
  linked_quiz_id?: string | null
  linked_quiz_title?: string | null
  likes_count: number
  comments_count: number
  views_count: number
  is_pinned: boolean
  is_essence: boolean
  created_at: string
  author: AuthorInfo
  is_liked_by_me: boolean
}

export interface PostCreate {
  category_code: string
  title: string
  content: string
  tags?: string[]
  linked_quiz_id?: string | null
  linked_quiz_title?: string | null
}

export interface PostListResponse {
  total: number
  items: PostOut[]
}

export async function fetchCategories(): Promise<CategoryOut[]> {
  const res = await client.get<CategoryOut[]>('/community/categories')
  return res.data
}

export async function fetchPosts(params?: {
  category?: string
  sort?: string
  q?: string
  limit?: number
  offset?: number
}): Promise<PostListResponse> {
  const res = await client.get<PostListResponse>('/community/posts', { params })
  return res.data
}

export async function fetchPostDetail(postId: string): Promise<PostOut> {
  const res = await client.get<PostOut>(`/community/posts/${postId}`)
  return res.data
}

export async function createPost(data: PostCreate): Promise<PostOut> {
  const res = await client.post<PostOut>('/community/posts', data)
  return res.data
}

export async function fetchComments(postId: string): Promise<CommentOut[]> {
  const res = await client.get<CommentOut[]>(`/community/posts/${postId}/comments`)
  return res.data
}

export async function createComment(postId: string, content: string): Promise<CommentOut> {
  const res = await client.post<CommentOut>(`/community/posts/${postId}/comments`, { content })
  return res.data
}

export async function toggleLikePost(postId: string): Promise<{ success: boolean; liked: boolean }> {
  const res = await client.post<{ success: boolean; liked: boolean }>(`/community/posts/${postId}/like`)
  return res.data
}
