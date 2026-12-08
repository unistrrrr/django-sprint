from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Comment, Post


def public_posts():
    return Q(is_published=True,
             category__is_published=True,
             pub_date__lte=timezone.now())


def posts_page(request, posts):
    posts = posts.select_related('author', 'category', 'location').annotate(
        comment_count=Count('comments')).order_by('-pub_date', '-pk')
    return Paginator(posts, 10).get_page(request.GET.get('page'))


def index(request):
    posts = Post.objects.filter(public_posts())
    return render(request, 'blog/index.html',
                  {'page_obj': posts_page(request, posts)})


def category_posts(request, category_slug):
    category = get_object_or_404(Category,
                                 slug=category_slug,
                                 is_published=True)
    posts = category.posts.filter(public_posts())
    return render(request, 'blog/category.html', {
        'category': category,
        'page_obj': posts_page(request, posts)
    })


def profile(request, username):
    author = get_object_or_404(get_user_model(), username=username)
    posts = author.posts.all()
    if author != request.user:
        posts = posts.filter(public_posts())
    return render(request, 'blog/profile.html', {
        'profile': author,
        'page_obj': posts_page(request, posts)
    })


@login_required
def edit_profile(request):
    form = ProfileForm(request.POST if request.method == 'POST' else None,
                       instance=request.user)
    if form.is_valid():
        author = form.save()
        return redirect('blog:profile', author.username)
    return render(request, 'blog/user.html', {'form': form})


def visible_post(request, post_id):
    visible = public_posts()
    if request.user.is_authenticated:
        visible |= Q(author=request.user)
    posts = Post.objects.select_related('author', 'category', 'location')
    return get_object_or_404(posts, visible, pk=post_id)


def detail_page(request, post, form):
    return render(
        request, 'blog/detail.html', {
            'post': post,
            'form': form,
            'comments': post.comments.select_related('author'),
        })


def post_detail(request, post_id):
    return detail_page(request, visible_post(request, post_id), CommentForm())


def post_form(request, post=None):
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES, instance=post)
    else:
        form = PostForm(instance=post)
    if form.is_valid():
        form.instance.author = request.user
        saved = form.save()
        if post is None:
            return redirect('blog:profile', request.user.username)
        return redirect('blog:post_detail', saved.pk)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def create_post(request):
    return post_form(request)


def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post.pk)
    return post_form(request, post)


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post.pk)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', request.user.username)
    return render(request, 'blog/create.html', {'form': {'instance': post}})


@login_required
@require_POST
def add_comment(request, post_id):
    post = visible_post(request, post_id)
    form = CommentForm(request.POST)
    if form.is_valid():
        form.instance.author = request.user
        form.instance.post = post
        form.save()
        return redirect('blog:post_detail', post.pk)
    return detail_page(request, post, form)


@login_required
def change_comment(request, post_id, comment_id, delete=False):
    comment = get_object_or_404(Comment, pk=comment_id, post_id=post_id)
    if request.user.pk != comment.author_id:
        return redirect('blog:post_detail', post_id)
    if delete:
        if request.method == 'POST':
            comment.delete()
            return redirect('blog:post_detail', post_id)
        return render(request, 'blog/comment.html', {'comment': comment})
    form = CommentForm(request.POST if request.method == 'POST' else None,
                       instance=comment)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            return redirect('blog:post_detail', post_id)
    return render(request, 'blog/comment.html', {
        'comment': comment,
        'form': form
    })
