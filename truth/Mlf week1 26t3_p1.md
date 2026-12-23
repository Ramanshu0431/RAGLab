Machine Learning Foundations
Week-1, Session-1

1. What is ML?
→ study of algorithms
→ improves automatically through data

How can we do a task

1. Human labour
Input → human → output

2. Programming
Input → Program → Output
created by human based on some hard-coded rules

3. ML
Human → Data
tool design
I → tool → O

Ex: y' → formula → output

To solve a problem using ML →
1. Data
2. some structural idea on the rules

Rule | Formula | Fits | Price @ 5BHK | Price @ 1BHK
A: straight line | 2 × rooms | ✓ | 10 | 2
B: line + slope | 2 × rooms + (rooms - 2)(rooms - 3)(rooms - 4) | ✓ | 16 | -4 → X
C: lookup table | | | 0 | 0 → X

Fit → loss on training data

cost = a × rooms + b × dist from school - c × dist from traffic prone road
cost = 3a + b - 5c
model → [a, b, c] using → predict cost
cost = a · room^2 + b · room

Data:
collection of vectors
features: [rooms, dist school, dist traffic]^T → [3, 1, 5]^T (X)
target → price → 7 (y)
Chennai | Mumbai | Delhi
(1, 0, 0)
(0, 1, 0)
(0, 0, 1)

Model:
simplification approximations
y = 3x_1 + 5x_2 - 2x_3

Learning Algo:
trying to fit (How) a chosen family of functions using the data → min Loss
linear
y = a x_1 + b x_2 + c x_3
x_1, x_2, x_3 → features
trying to learn/fit parameters ← (a, b, c) using data
(10, 2, 3) →
(5, -1, 2) →

Diff a, b, c give diff models.
Learning algo searches over (a, b, c) to find the best model based on some loss function.

Models
Predictive → regression (predict a number), classification (predict a label)
Probabilistic → how likely is (probability) something?

Learning

Supervised
Data + labels
[X] + y
curve-fitting
X, y → {(x_i, y_i)}
Aim → f(x_i) ≈ y_i
Regression → y is a number
Classification → y is a label

y = mx + c
f(x) ≈ mx + c for (x_i, y_i)
Loss → min (1/n) Σ_i (f(x_i) - y_i)^2
SSE
f(x_i) - y_i → 0.1, 0.01, 5, 25
same for x_2, ..., x_n
y = w^T x + b

Unsupervised
Data (no labels)
X