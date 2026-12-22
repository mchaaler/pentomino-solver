% Katamino as an answer set program, solved by clingo (see asp.py).
%
% Facts generated from the compiled placements (compile_problem):
%   cell(C)          C is an empty cell of the board (bit c*5 + r)
%   pool(K)          piece K may be placed (lower-case letter: f, i, l, ...)
%   placement(P, K)  placement number P puts piece K
%   covers(P, C)     placement P covers cell C
%   low(P, C)        C is the lowest cell of placement P

% Generate: any set of placements of pool pieces.
{ place(P) : placement(P, K), pool(K) }.

% Test: every empty cell is covered exactly once...
:- cell(C), not 1 { place(P) : covers(P, C) } 1.
% ... and every piece is placed at most once.
:- pool(K), 2 { place(P) : placement(P, K) }.

% Search hint (active with --heuristic=Domain): decide first to place a placement whose
% lowest cell comes first, as the backtracking solvers do. It changes the speed, never
% the answers.
#heuristic place(P) : low(P, C). [-C, true]

% A model is a solution: only the chosen placements are shown.
#show place/1.
