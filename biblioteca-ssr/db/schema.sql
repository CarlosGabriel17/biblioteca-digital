
DROP TABLE IF EXISTS prestamos;
DROP TABLE IF EXISTS libros;
DROP TABLE IF EXISTS usuarios;
-- 1. Tabla de Libros
CREATE TABLE libros (
    id SERIAL PRIMARY KEY,
    isbn VARCHAR(20) NOT NULL UNIQUE,
    titulo VARCHAR(150) NOT NULL,
    autor VARCHAR(120) NOT NULL,
    categoria VARCHAR(60) NOT NULL,
    anio_publicacion INT CHECK (anio_publicacion BETWEEN 1450 AND 2030),
    stock_total INT NOT NULL CHECK (stock_total >= 1),
    stock_disponible INT NOT NULL CHECK (stock_disponible >= 0 AND stock_disponible <= stock_total),
    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
-- 2. Tabla de Usuarios (Lectores)
CREATE TABLE usuarios (
    id SERIAL PRIMARY KEY,
    matricula VARCHAR(30) NOT NULL UNIQUE,
    nombre_completo VARCHAR(120) NOT NULL,
    correo VARCHAR(120) NOT NULL UNIQUE,
    telefono VARCHAR(20),
    tipo VARCHAR(20) NOT NULL CHECK (tipo IN ('Estudiante', 'Docente', 'Externo')),
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
-- 3. Tabla de Préstamos y Devoluciones
CREATE TABLE prestamos (
    id SERIAL PRIMARY KEY,
    libro_id INT NOT NULL REFERENCES libros(id) ON DELETE RESTRICT,
    usuario_id INT NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    fecha_prestamo DATE NOT NULL DEFAULT CURRENT_DATE,
    fecha_limite DATE NOT NULL,
    fecha_devolucion DATE,
    estado VARCHAR(20) NOT NULL DEFAULT 'Activo' CHECK (estado IN ('Activo', 'Devuelto')),
    notas TEXT,
    CONSTRAINT chk_fechas_prestamo CHECK (fecha_limite >= fecha_prestamo)
);
-- Índices para acelerar búsquedas y filtros SSR
CREATE INDEX idx_libros_categoria ON libros(categoria);
CREATE INDEX idx_prestamos_estado ON prestamos(estado);
CREATE INDEX idx_prestamos_usuario ON prestamos(usuario_id);
CREATE INDEX idx_prestamos_libro ON prestamos(libro_id);

INSERT INTO libros (isbn, titulo, autor, categoria, anio_publicacion, stock_total, stock_disponible) VALUES
('978-6073208178', 'Redes de Computadoras', 'Andrew S. Tanenbaum', 'Redes', 2012, 5, 4),
('978-0132350884', 'Clean Code', 'Robert C. Martin', 'Programación', 2008, 3, 2),
('978-8448190330', 'Fundamentos de Bases de Datos', 'Abraham Silberschatz', 'Bases de Datos', 2014, 4, 4),
('978-6070728792', 'Cien años de soledad', 'Gabriel García Márquez', 'Literatura', 1967, 6, 6),
('978-1492056355', 'Architecture Patterns with Python', 'Harry Percival', 'Programación', 2020, 2, 1),
('978-8441541672', 'Sistemas Operativos Modernos', 'Andrew S. Tanenbaum', 'Sistemas', 2015, 3, 3),
('978-6071135148', 'El arte de la intrusión', 'Kevin Mitnick', 'Ciberseguridad', 2005, 1, 1);

INSERT INTO usuarios (matricula, nombre_completo, correo, telefono, tipo, activo) VALUES
('211130101', 'Ana Sofía Ramírez López', 'ana.ramirez@instituto.edu.mx', '5512345678', 'Estudiante', TRUE),
('211130102', 'Diego Alejandro Morales Cruz', 'diego.morales@instituto.edu.mx', '5587654321', 'Estudiante', TRUE),
('DOC-0045', 'Mtro. Ricardo Hernández Vega', 'rhernandez@instituto.edu.mx', '5523456789', 'Docente', TRUE),
('211130108', 'Valeria Mendoza Torres', 'valeria.mendoza@instituto.edu.mx', '5598765432', 'Estudiante', TRUE),
('EXT-0012', 'Jorge Luis Castillo Pérez', 'jorge.castillo@correo.com', '5534567890', 'Externo', FALSE);

-- Préstamos con fechas dinámicas para mostrar activos, atrasados y devueltos
INSERT INTO prestamos (libro_id, usuario_id, fecha_prestamo, fecha_limite, fecha_devolucion, estado, notas) VALUES
(1, 1, CURRENT_DATE - INTERVAL '2 days', CURRENT_DATE + INTERVAL '5 days', NULL, 'Activo', 'Préstamo para práctica de laboratorio'),
(2, 2, CURRENT_DATE - INTERVAL '12 days', CURRENT_DATE - INTERVAL '3 days', NULL, 'Activo', 'Pendiente de notificación por atraso'),
(5, 3, CURRENT_DATE - INTERVAL '1 day', CURRENT_DATE + INTERVAL '14 days', NULL, 'Activo', 'Material de apoyo para clase'),
(3, 4, CURRENT_DATE - INTERVAL '20 days', CURRENT_DATE - INTERVAL '10 days', CURRENT_DATE - INTERVAL '11 days', 'Devuelto', 'Entregado en buen estado'),
(4, 1, CURRENT_DATE - INTERVAL '15 days', CURRENT_DATE - INTERVAL '5 days', CURRENT_DATE - INTERVAL '6 days', 'Devuelto', 'Sin observaciones');
-- ==========================================
-- CARGA MASIVA: 83 LIBROS ADICIONALES (TOTAL: 90)
-- ==========================================

INSERT INTO libros (isbn, titulo, autor, categoria, anio_publicacion, stock_total, stock_disponible) VALUES
-- REDES (9)
('978-0133594140', 'Computer Networking: A Top-Down Approach', 'James F. Kurose', 'Redes', 2016, 4, 4),
('978-0136066996', 'Data and Computer Communications', 'William Stallings', 'Redes', 2013, 3, 3),
('978-1587147029', 'CCNA 200-301 Official Cert Guide Vol. 1', 'Wendell Odom', 'Redes', 2019, 5, 5),
('978-1587147036', 'CCNA 200-301 Official Cert Guide Vol. 2', 'Wendell Odom', 'Redes', 2019, 5, 5),
('978-0321336316', 'TCP/IP Illustrated, Vol. 1', 'W. Richard Stevens', 'Redes', 2011, 2, 2),
('978-1593278021', 'Practical Packet Analysis', 'Chris Sanders', 'Redes', 2017, 3, 3),
('978-1491952924', 'Network Programmability and Automation', 'Jason Edelman', 'Redes', 2018, 2, 2),
('978-0123850591', 'Computer Networks: A Systems Approach', 'Larry L. Peterson', 'Redes', 2011, 4, 4),
('978-8441536616', 'Redes Cisco: Curso práctico de formación', 'Ernesto Ariganello', 'Redes', 2015, 6, 6),

-- PROGRAMACIÓN (12)
('978-0135957059', 'The Pragmatic Programmer', 'David Thomas y Andrew Hunt', 'Programación', 2019, 4, 4),
('978-0201633610', 'Design Patterns: Elements of Reusable Object-Oriented Software', 'Erich Gamma', 'Programación', 1994, 3, 3),
('978-0134757599', 'Refactoring: Improving the Design of Existing Code', 'Martin Fowler', 'Programación', 2018, 3, 3),
('978-1491946008', 'Fluent Python', 'Luciano Ramalho', 'Programación', 2015, 4, 4),
('978-1593279288', 'Python Crash Course', 'Eric Matthes', 'Programación', 2019, 6, 6),
('978-1593279929', 'Automate the Boring Stuff with Python', 'Al Sweigart', 'Programación', 2019, 5, 5),
('978-1593279509', 'Eloquent JavaScript', 'Marijn Haverbeke', 'Programación', 2018, 4, 4),
('978-1491904244', 'You Don''t Know JS: Up & Going', 'Kyle Simpson', 'Programación', 2015, 3, 3),
('978-0262046305', 'Introduction to Algorithms', 'Thomas H. Cormen', 'Programación', 2022, 4, 4),
('978-0134685991', 'Effective Java', 'Joshua Bloch', 'Programación', 2018, 3, 3),
('978-0131103627', 'The C Programming Language', 'Brian W. Kernighan', 'Programación', 1988, 5, 5),
('978-1617292231', 'Grokking Algorithms', 'Aditya Bhargava', 'Programación', 2016, 4, 4),

-- BASES DE DATOS (8)
('978-1449373320', 'Designing Data-Intensive Applications', 'Martin Kleppmann', 'Bases de Datos', 2017, 4, 4),
('978-0133970777', 'Fundamentals of Database Systems', 'Ramez Elmasri', 'Bases de Datos', 2015, 5, 5),
('978-1492057611', 'Learning SQL', 'Alan Beaulieu', 'Bases de Datos', 2020, 4, 4),
('978-1718501065', 'Practical SQL', 'Anthony DeBarros', 'Bases de Datos', 2022, 3, 3),
('978-1492082750', 'PostgreSQL: Up and Running', 'Regina O. Obe', 'Bases de Datos', 2017, 3, 3),
('978-1491954461', 'MongoDB: The Definitive Guide', 'Shannon Bradshaw', 'Bases de Datos', 2019, 3, 3),
('978-1492080510', 'High Performance MySQL', 'Silvia Botros', 'Bases de Datos', 2021, 2, 2),
('978-0321826626', 'NoSQL Distilled', 'Pramod J. Sadalage', 'Bases de Datos', 2012, 3, 3),

-- CIBERSEGURIDAD (9)
('978-1593275648', 'Hacking: The Art of Exploitation', 'Jon Erickson', 'Ciberseguridad', 2008, 3, 3),
('978-1118026472', 'The Web Application Hacker''s Handbook', 'Dafydd Stuttard', 'Ciberseguridad', 2011, 2, 2),
('978-1593275907', 'Penetration Testing: A Hands-On Introduction', 'Georgia Weidman', 'Ciberseguridad', 2014, 4, 4),
('978-1718501126', 'Black Hat Python', 'Justin Seitz', 'Ciberseguridad', 2021, 3, 3),
('978-1593272906', 'Practical Malware Analysis', 'Michael Sikorski', 'Ciberseguridad', 2012, 2, 2),
('978-0134794105', 'Computer Security: Principles and Practice', 'William Stallings', 'Ciberseguridad', 2017, 4, 4),
('978-1492056553', 'Serious Cryptography', 'Jean-Philippe Aumasson', 'Ciberseguridad', 2017, 2, 2),
('978-1119433385', 'Social Engineering: The Science of Human Hacking', 'Christopher Hadnagy', 'Ciberseguridad', 2018, 3, 3),
('978-1593278854', 'Linux Basics for Hackers', 'OccupyTheWeb', 'Ciberseguridad', 2018, 5, 5),

-- SISTEMAS (8)
('978-1119800361', 'Operating System Concepts', 'Abraham Silberschatz', 'Sistemas', 2018, 5, 5),
('978-1593279523', 'The Linux Command Line', 'William Shotts', 'Sistemas', 2019, 4, 4),
('978-1593275679', 'How Linux Works', 'Brian Ward', 'Sistemas', 2021, 3, 3),
('978-0134092669', 'Computer Systems: A Programmer''s Perspective', 'Randal E. Bryant', 'Sistemas', 2015, 3, 3),
('978-0128119051', 'Computer Architecture: A Quantitative Approach', 'John L. Hennessy', 'Sistemas', 2017, 2, 2),
('978-0134277554', 'UNIX and Linux System Administration Handbook', 'Evi Nemeth', 'Sistemas', 2017, 3, 3),
('978-1491929124', 'Site Reliability Engineering', 'Betsy Beyer', 'Sistemas', 2016, 2, 2),
('978-1492078005', 'Docker: Up & Running', 'Sean P. Kane', 'Sistemas', 2023, 4, 4),

-- INTELIGENCIA ARTIFICIAL (8)
('978-0134610993', 'Artificial Intelligence: A Modern Approach', 'Stuart Russell y Peter Norvig', 'Inteligencia Artificial', 2020, 4, 4),
('978-1098125974', 'Hands-On Machine Learning with Scikit-Learn, Keras, and TensorFlow', 'Aurélien Géron', 'Inteligencia Artificial', 2022, 4, 4),
('978-0262035613', 'Deep Learning', 'Ian Goodfellow', 'Inteligencia Artificial', 2016, 3, 3),
('978-1617296864', 'Deep Learning with Python', 'François Chollet', 'Inteligencia Artificial', 2021, 3, 3),
('978-1098104030', 'Python for Data Analysis', 'Wes McKinney', 'Inteligencia Artificial', 2022, 4, 4),
('978-0387310732', 'Pattern Recognition and Machine Learning', 'Christopher M. Bishop', 'Inteligencia Artificial', 2006, 2, 2),
('978-1492041139', 'Data Science from Scratch', 'Joel Grus', 'Inteligencia Artificial', 2019, 3, 3),
('978-1098118952', 'Natural Language Processing with Transformers', 'Lewis Tunstall', 'Inteligencia Artificial', 2022, 2, 2),

-- INGENIERÍA DE SOFTWARE (7)
('978-0133943030', 'Software Engineering', 'Ian Sommerville', 'Ingeniería de Software', 2015, 5, 5),
('978-1260548006', 'Ingeniería del Software: Un enfoque práctico', 'Roger S. Pressman', 'Ingeniería de Software', 2020, 5, 5),
('978-0134494166', 'Clean Architecture', 'Robert C. Martin', 'Ingeniería de Software', 2017, 4, 4),
('978-0321125217', 'Domain-Driven Design', 'Eric Evans', 'Ingeniería de Software', 2003, 2, 2),
('978-0201835953', 'The Mythical Man-Month', 'Frederick P. Brooks Jr.', 'Ingeniería de Software', 1995, 3, 3),
('978-1492043454', 'Fundamentals of Software Architecture', 'Mark Richards', 'Ingeniería de Software', 2020, 3, 3),
('978-1942788294', 'The Phoenix Project', 'Gene Kim', 'Ingeniería de Software', 2018, 4, 4),

-- MATEMÁTICAS (6)
('978-6075265513', 'Cálculo de una variable: Trascendentes tempranas', 'James Stewart', 'Matemáticas', 2018, 6, 6),
('978-6073238021', 'Álgebra Lineal y sus Aplicaciones', 'David C. Lay', 'Matemáticas', 2016, 5, 5),
('978-1259676512', 'Matemáticas Discretas y sus Aplicaciones', 'Kenneth H. Rosen', 'Matemáticas', 2019, 5, 5),
('978-6075228297', 'Ecuaciones Diferenciales con Problemas con Valores en la Frontera', 'Dennis G. Zill', 'Matemáticas', 2018, 4, 4),
('978-6073214179', 'Probabilidad y Estadística para Ingeniería y Ciencias', 'Ronald E. Walpole', 'Matemáticas', 2012, 4, 4),
('978-6071512949', 'Métodos Numéricos para Ingenieros', 'Steven C. Chapra', 'Matemáticas', 2015, 3, 3),

-- LITERATURA (8)
('978-6070728778', 'Pedro Páramo', 'Juan Rulfo', 'Literatura', 1955, 5, 5),
('978-8420412146', 'Don Quijote de la Mancha', 'Miguel de Cervantes', 'Literatura', 1605, 4, 4),
('978-6070729003', 'El laberinto de la soledad', 'Octavio Paz', 'Literatura', 1950, 4, 4),
('978-8499890944', '1984', 'George Orwell', 'Literatura', 1949, 6, 6),
('978-6073155960', 'Rayuela', 'Julio Cortázar', 'Literatura', 1963, 3, 3),
('978-8466331852', 'La sombra del viento', 'Carlos Ruiz Zafón', 'Literatura', 2001, 4, 4),
('978-6070743924', 'El Llano en llamas', 'Juan Rulfo', 'Literatura', 1953, 4, 4),
('978-8497592208', 'Crónica de una muerte anunciada', 'Gabriel García Márquez', 'Literatura', 1981, 5, 5),

-- HISTORIA Y CIENCIA FICCIÓN (8)
('978-6073129763', 'Sapiens: De animales a dioses', 'Yuval Noah Harari', 'Historia', 2014, 4, 4),
('978-6071601162', 'Visión de los vencidos', 'Miguel León-Portilla', 'Historia', 1959, 5, 5),
('978-6071609588', 'Nueva historia mínima de México', 'Pablo Escalante Gonzalbo', 'Historia', 2004, 4, 4),
('978-8499420066', 'Breve historia del mundo', 'Ernst H. Gombrich', 'Historia', 1936, 4, 4),
('978-8497596824', 'Dune', 'Frank Herbert', 'Ciencia Ficción', 1965, 4, 4),
('978-8497599245', 'Fundación', 'Isaac Asimov', 'Ciencia Ficción', 1951, 5, 5),
('978-8497594257', 'Fahrenheit 451', 'Ray Bradbury', 'Ciencia Ficción', 1953, 4, 4),
('978-8435015745', 'Yo, Robot', 'Isaac Asimov', 'Ciencia Ficción', 1950, 4, 4)
ON CONFLICT (isbn) DO NOTHING;

-- Comprobación rápida: debería devolver 90
SELECT COUNT(*) AS total_libros FROM libros;