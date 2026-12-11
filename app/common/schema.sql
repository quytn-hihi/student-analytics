-- Lược đồ cơ sở dữ liệu. Chạy lại nhiều lần được: chỉ tạo những gì còn thiếu.
--
-- Cách ly dữ liệu: mọi bảng đều có user_id, và khóa ngoại luôn gồm cả user_id,
-- nên dữ liệu của giảng viên này không thể gắn vào dữ liệu của giảng viên khác.

create table if not exists public.users (
    id            bigint generated always as identity primary key,
    username      text not null unique check (username ~ '^[a-z0-9._]{3,30}$'),
    password_hash text not null,
    full_name     text not null check (btrim(full_name) <> ''),
    email         text not null check (btrim(email) <> ''),
    department    text not null default '',
    created_at    timestamptz not null default now()
);

create table if not exists public.academic_years (
    id         bigint generated always as identity primary key,
    user_id    bigint not null references public.users (id) on delete cascade,
    start_year smallint not null check (start_year between 2000 and 2100),
    unique (user_id, start_year),
    unique (id, user_id)
);

create table if not exists public.semesters (
    id               bigint generated always as identity primary key,
    user_id          bigint not null,
    academic_year_id bigint not null,
    number           smallint not null check (number in (1, 2)),
    unique (academic_year_id, number),
    unique (id, user_id),
    foreign key (academic_year_id, user_id)
        references public.academic_years (id, user_id) on delete cascade
);

create table if not exists public.courses (
    id                bigint generated always as identity primary key,
    user_id           bigint not null,
    semester_id       bigint not null,
    code              text not null check (code <> '' and code = upper(btrim(code))),
    name              text not null check (btrim(name) <> ''),
    credits           smallint not null check (credits between 1 and 20),
    weight_attendance smallint not null default 10 check (weight_attendance between 0 and 100),
    weight_homework   smallint not null default 20 check (weight_homework between 0 and 100),
    weight_midterm    smallint not null default 20 check (weight_midterm between 0 and 100),
    weight_final      smallint not null default 50 check (weight_final between 0 and 100),
    unique (semester_id, code),
    unique (id, user_id),
    check (weight_attendance + weight_homework + weight_midterm + weight_final = 100),
    foreign key (semester_id, user_id)
        references public.semesters (id, user_id) on delete cascade
);

-- Tìm các kỳ khác có cùng mã môn của cùng giảng viên
create index if not exists courses_user_code_idx on public.courses (user_id, code);

create table if not exists public.students (
    id           bigint generated always as identity primary key,
    user_id      bigint not null references public.users (id) on delete cascade,
    student_code text not null check (student_code ~ '^\d{2}[A-Z]{2}\d{3}$'),
    full_name    text not null check (btrim(full_name) <> ''),
    unique (user_id, student_code),
    unique (id, user_id)
);

-- Một dòng là một sinh viên trong một môn. Điểm trống là NULL.
create table if not exists public.enrollments (
    id         bigint generated always as identity primary key,
    user_id    bigint not null,
    course_id  bigint not null,
    student_id bigint not null,
    attendance numeric(3, 1) check (attendance between 0 and 10),
    homework   numeric(3, 1) check (homework between 0 and 10),
    midterm    numeric(3, 1) check (midterm between 0 and 10),
    final      numeric(3, 1) check (final between 0 and 10),
    unique (course_id, student_id),
    foreign key (course_id, user_id)
        references public.courses (id, user_id) on delete cascade,
    foreign key (student_id, user_id)
        references public.students (id, user_id) on delete cascade
);

-- Chỉ mục cho khóa ngoại, để xóa dây chuyền không phải quét cả bảng
create index if not exists semesters_year_user_idx on public.semesters (academic_year_id, user_id);
create index if not exists courses_semester_user_idx on public.courses (semester_id, user_id);
create index if not exists enrollments_course_user_idx on public.enrollments (course_id, user_id);
create index if not exists enrollments_student_user_idx on public.enrollments (student_id, user_id);

-- Sinh viên không còn học môn nào thì xóa khỏi danh sách của giảng viên.
create or replace function public.delete_orphan_students() returns trigger
language plpgsql
set search_path = ''
as $$
begin
    delete from public.students s
    using (select distinct student_id from removed) r
    where s.id = r.student_id
      and not exists (select 1 from public.enrollments e where e.student_id = s.id);
    return null;
end;
$$;

create or replace trigger enrollments_delete_orphans
    after delete on public.enrollments
    referencing old table as removed
    for each statement
    execute function public.delete_orphan_students();

-- Supabase mở schema public qua Data API. Ứng dụng kết nối thẳng PostgreSQL nên
-- khóa hẳn đường đó: bật RLS, không có policy, và thu hồi quyền.
alter table public.users          enable row level security;
alter table public.academic_years enable row level security;
alter table public.semesters      enable row level security;
alter table public.courses        enable row level security;
alter table public.students       enable row level security;
alter table public.enrollments    enable row level security;

do $$
declare
    api_role text;
begin
    for api_role in select rolname from pg_roles where rolname in ('anon', 'authenticated')
    loop
        execute format(
            'revoke all on public.users, public.academic_years, public.semesters,'
            ' public.courses, public.students, public.enrollments from %I', api_role);
        execute format('revoke all on function public.delete_orphan_students() from %I', api_role);
    end loop;
end;
$$;
revoke all on function public.delete_orphan_students() from public;
