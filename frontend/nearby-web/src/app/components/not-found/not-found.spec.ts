import { ComponentFixture, TestBed } from '@angular/core/testing';
import { NotFound } from './not-found';

describe('NotFound', () => {
  let component: NotFound;
  let fixture: ComponentFixture<NotFound>;

  //Prima di ogni singolo test
  beforeEach(async () => {
    //registra NotFound nell'ambiente di test
    await TestBed.configureTestingModule({
      imports: [NotFound],
    }).compileComponents();

    fixture = TestBed.createComponent(NotFound);
    //estrae l'istanza della classe NotFound per poter ispezionare proprietà o chiamare metodi.
    component = fixture.componentInstance;
    //attende che eventuali operazioni asincrone o aggiornamenti iniziali del test siano completati.
    await fixture.whenStable();
  });


  //test dovrebbe crearsi se non si crea 404
  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
