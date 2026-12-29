from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, BufferedInputFile, InputMediaDocument
from .api import api, MangaAPIError
from .config import SOURCES, config
from .keyboards import source_keyboard, results_keyboard, chapter_keyboard

router=Router()

class SearchFlow(StatesGroup):
    waiting_query=State()

# Per-process search cache; results are short-lived and never contain credentials.
SEARCH_CACHE: dict[int, dict] = {}

@router.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer('📚 أهلاً بك في بوت مانجا ناو\n\nاختر مصدر المانجا، وبعدها اكتب اسم العمل للبحث.', reply_markup=source_keyboard())

@router.message(Command('sources'))
async def sources(message: Message):
    try:
        data=await api.sources()
        lines=[]
        for item in data:
            name=item.get('name') or item.get('id') or item.get('key') or 'Source'
            status=item.get('status') or 'available'
            lines.append(f'• {name}: {status}')
        await message.answer('المصادر التي أعلن عنها المحرك:\n'+'\n'.join(lines) if lines else 'لم يرجع المحرك قائمة مصادر.')
    except MangaAPIError as exc:
        await message.answer(f'تعذر الاتصال بمحرك المانجا: {exc}')

@router.callback_query(F.data.startswith('src:'))
async def choose_source(call: CallbackQuery, state: FSMContext):
    source=call.data.split(':',1)[1]
    if source not in SOURCES:
        await call.answer('مصدر غير معروف',show_alert=True); return
    await state.update_data(source=source)
    await state.set_state(SearchFlow.waiting_query)
    await call.message.answer(f'🔍 اكتب اسم المانجا للبحث في {SOURCES[source]}.')
    await call.answer()

@router.message(SearchFlow.waiting_query)
async def do_search(message: Message, state: FSMContext):
    query=(message.text or '').strip()
    if len(query)<2:
        await message.answer('اكتب اسمًا أطول للبحث.'); return
    data=await state.get_data(); source=data.get('source','atheertoon')
    wait=await message.answer('⏳ جاري البحث...')
    try:
        items=await api.search(source,query)
        SEARCH_CACHE[message.from_user.id]={'source':source,'items':items[:10]}
        if not items:
            await wait.edit_text('لم أجد نتائج. جرّب اسماً آخر أو مصدراً مختلفاً.'); return
        lines=[f'وجدت {len(items)} نتيجة في {SOURCES[source]}، اختر العمل:']
        await wait.edit_text('\n'.join(lines),reply_markup=results_keyboard(items,source))
        await state.clear()
    except MangaAPIError as exc:
        await wait.edit_text(f'تعذر البحث من المصدر حالياً.\n{exc}')

@router.callback_query(F.data=='new_search')
async def new_search(call: CallbackQuery, state: FSMContext):
    await state.clear(); await call.message.answer('اختر المصدر:',reply_markup=source_keyboard()); await call.answer()

@router.callback_query(F.data.startswith('manga:'))
async def open_manga(call: CallbackQuery):
    _,source,index=call.data.split(':',2)
    cache=SEARCH_CACHE.get(call.from_user.id,{})
    items=cache.get('items',[])
    try: item=items[int(index)]
    except (IndexError,ValueError):
        await call.answer('انتهت صلاحية النتائج. ابحث مرة أخرى.',show_alert=True); return
    manga_id=str(item.get('id') or item.get('slug') or item.get('url') or '')
    if not manga_id:
        await call.answer('نتيجة البحث لا تحتوي على معرّف للعمل.',show_alert=True); return
    title=str(item.get('title') or item.get('name') or 'مانجا')
    await call.answer()
    try:
        details=await api.details(source,manga_id)
        chapters=await api.chapters(source,manga_id)
        description=str(details.get('description') or details.get('synopsis') or 'لا يوجد ملخص متاح.')[:700]
        text=f'📖 {title}\n\n{description}\n\nعدد الفصول: {len(chapters)}\nاختر الفصل:'
        await call.message.answer(text,reply_markup=chapter_keyboard(chapters,source,manga_id))
        SEARCH_CACHE[call.from_user.id]['chapters']={manga_id:chapters[:30]}
    except MangaAPIError as exc:
        await call.message.answer(f'تعذر فتح العمل: {exc}')

@router.callback_query(F.data.startswith('chapter:'))
async def open_chapter(call: CallbackQuery):
    _,source,manga_id,index=call.data.split(':',3)
    cache=SEARCH_CACHE.get(call.from_user.id,{})
    chapters=cache.get('chapters',{}).get(manga_id,[])
    try: chapter=chapters[int(index)]
    except (IndexError,ValueError):
        await call.answer('انتهت صلاحية قائمة الفصول.',show_alert=True); return
    chapter_id=str(chapter.get('id') or chapter.get('number') or chapter.get('slug') or '')
    if not chapter_id:
        await call.answer('الفصل لا يحتوي على معرّف.',show_alert=True); return
    await call.answer('جاري جلب الصور الأصلية...')
    status=await call.message.answer('⏳ يتم تنزيل صفحات الفصل الأصلية دون تعديل أو ضغط...')
    try:
        pages=await api.pages(source,manga_id,chapter_id)
        urls=[]
        for page in pages:
            if isinstance(page,str):
                url=page
            elif isinstance(page,dict):
                url=page.get('original_url') or page.get('image_url') or page.get('url') or page.get('image') or page.get('src')
            else:
                url=None
            if url and str(url).startswith('http'):
                urls.append(str(url))
        if not urls:
            await status.edit_text('لم يرجع المصدر صوراً لهذا الفصل.')
            return

        title=str(chapter.get('title') or chapter.get('number') or chapter_id)
        sent=0
        # Telegram document uploads preserve the downloaded source bytes.
        # Do not use sendPhoto: Telegram may resize/re-encode photos.
        for offset in range(0,len(urls),10):
            chunk=urls[offset:offset+10]
            media=[]
            for position,url in enumerate(chunk, start=offset+1):
                raw,filename=await api.download_original(url)
                safe_name=''.join(ch if ch.isalnum() or ch in '._-' else '_' for ch in filename)[:100]
                if not safe_name:
                    safe_name=f'page_{position}.jpg'
                upload=BufferedInputFile(raw,filename=f'{position:03d}_{safe_name}')
                media.append(InputMediaDocument(media=upload,caption=f'{title} — صفحة {position}' if position==1 else None))
            if len(media)==1:
                await call.message.answer_document(media[0].media,caption=media[0].caption)
            else:
                await call.message.answer_media_group(media=media)
            sent += len(media)
            await status.edit_text(f'📄 {title}\nتم إرسال {sent} من {len(urls)} صفحة أصلية...')
        await status.edit_text(f'✅ اكتمل الفصل: {title}\nعدد الصفحات: {sent}\nتم إرسال الملفات الأصلية دون معالجة أو ضغط.')
    except MangaAPIError as exc:
        await status.edit_text(f'تعذر جلب الصور الأصلية من المصدر: {exc}')
    except Exception as exc:
        await status.edit_text(f'حدث خطأ أثناء إرسال صفحات الفصل: {type(exc).__name__}: {exc}')

@router.message(Command('status'))
async def status(message: Message):
    if config.owner_id and message.from_user.id != config.owner_id: return
    try:
        data=await api.sources()
        await message.answer(f'✅ البوت متصل بالمحرك.\nالمصادر المعلنة: {len(data)}')
    except MangaAPIError as exc:
        await message.answer(f'⚠️ المحرك غير متاح: {exc}')
